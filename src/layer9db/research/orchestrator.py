"""Autonomous research run without encryption (ADR-0006).

Phases: A (question, propositions, prior work, rounds and tasks) → B (independent initial work in
fresh contexts, registered as blind reviews via tasks) → C (automatic disclosure, up to two
anti-Delphi passes, automatic closing) → D (status by the deterministic rules) → E (report).

Every write goes through ``Layer9.submit``; the engine enforces every rule (blindness, no
self-review, cross-examination, responses to objections, regular transitions). The orchestrator
never decides an outcome and never invents content: when a model's answer is unusable after one
repair request, that contribution is missing and the report says so.

Roles in the identity chain:
* operator (human): administrative steps of this run — authorised by starting the run;
* harness (tool, ``harness: true``): relays each model's answer; independence is ``declared``
  (fresh stateless API contexts, not attested);
* automation (tool, ``automation: true``): regular phase transitions only;
* one LLM identity per model (``declared_model`` = the OpenRouter model id).
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

from .. import access, query, rules, tasks
from ..engine import Layer9, OpError
from . import prompts
from .models import BudgetExceeded, Client, ModelError, family_of

HARNESS_STATEMENT = (
    "Erklärung des Orchestrierungswerkzeugs (harness): frischer, zustandsloser API-Kontext; "
    "übermittelt wurden nur die Fallunterlagen und das Eingangspaket der Runde, keine fremden "
    "Gutachten. Nicht technisch attestiert.")


@dataclass
class RunConfig:
    reviewers: list[str]
    formulator: str | None = None
    max_tokens_initial: int = 6000
    max_tokens_revision: int = 6000
    max_tokens_formulation: int = 2000
    anti_delphi_passes: int = 2
    max_questions_per_model: int = 2
    parallel: int = 3

    def check(self) -> None:
        fams = {family_of(m) for m in self.reviewers}
        if len(self.reviewers) < 3 or len(fams) < 3:
            raise ValueError("at least three reviewers of three different model families")
        if not 1 <= self.anti_delphi_passes <= 2:
            raise ValueError("one or two anti-Delphi passes")
        if self.formulator and family_of(self.formulator) in fams:
            raise ValueError("the formulator must come from a family that does not review")


@dataclass
class RunResult:
    mode: str
    started: str
    seconds: float = 0.0
    questions: dict[str, str] = field(default_factory=dict)          # case id → Q-n
    models: dict[str, str] = field(default_factory=dict)             # model id → I-n
    claims: list[dict[str, Any]] = field(default_factory=list)       # per proposition
    contributions: list[dict[str, Any]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    # structured: one entry per missing or refused contribution (ADR-0008 §5): case, label,
    # model, purpose, cause (budget | content_filter | output_limit | http_error | network |
    # technical_other | unusable_answer | engine_rejected | no_task), detail
    failures: list[dict[str, Any]] = field(default_factory=list)
    # every model answer as received, with its prompt and what the parser needed, so that a
    # later parser correction can re-read it without a new model call (ADR-0008 §5, the DESi
    # jury lesson). Synthetic case material only; never the API key.
    responses: list[dict[str, Any]] = field(default_factory=list)
    stopped: str | None = None


class ResearchRun:
    def __init__(self, db: Layer9, client: Client, config: RunConfig, *,
                 operator: str | None = None):
        config.check()
        self.db, self.client, self.cfg = db, client, config
        self.conn = db.conn
        self.result = RunResult(mode=client.name, started=time.strftime("%Y-%m-%d %H:%M UTC",
                                                                        time.gmtime()))
        self.operator = operator or self._operator()
        self.harness = self._identity("tool", "research orchestrator (harness)", harness=True)
        self.bot = self._identity("tool", "research automation", automation=True)
        for m in config.reviewers:
            self._model(m)
        self._ensure_status_logic()
        self.items: list[dict[str, Any]] = []      # per proposition: case, label, handle, round
        self.outputs: dict[tuple[str, str], dict[str, Any]] = {}

    # ── identities and writes ────────────────────────────────────────────────────────────────

    def _operator(self) -> str:
        row = self.conn.execute("SELECT handle FROM identities WHERE kind='human' "
                                "ORDER BY created_seq LIMIT 1").fetchone()
        if row:
            return row[0]
        return self.db.submit("register_identity", {"kind": "human", "label": "operator"},
                              actor=None).handle

    def _ensure_status_logic(self) -> None:
        """Rounds of this run use status logic 2 (ADR-0007). If the node's current rule set is
        older, the operator adds one: an administrative step authorised by starting the run."""
        cur = self.conn.execute("SELECT version, params_json FROM rulesets ORDER BY "
                                "created_seq DESC, version DESC LIMIT 1").fetchone()
        if rules.status_logic(json.loads(cur["params_json"])) >= 2:
            return
        taken = {r[0] for r in self.conn.execute("SELECT version FROM rulesets")}
        n = 3
        while f"rs-{n}" in taken:
            n += 1
        self.admin("set_ruleset", {"version": f"rs-{n}",
                                   "params": {**json.loads(cur["params_json"]),
                                              "status_logic": 2}})

    def _model(self, m: str) -> str:
        """The model's identity (registered on first use: the formulator only when needed)."""
        if m not in self.result.models:
            self.result.models[m] = self._identity(
                "llm", f"openrouter:{m}", model_family=family_of(m), declared_model=m)
            self.by_handle = {h: mm for mm, h in self.result.models.items()}
        return self.result.models[m]

    def _identity(self, kind: str, label: str, **extra: Any) -> str:
        row = self.conn.execute("SELECT handle FROM identities WHERE kind=? AND label=? "
                                "ORDER BY created_seq DESC LIMIT 1", (kind, label)).fetchone()
        if row:
            return row[0]
        return self.db.submit("register_identity", {"kind": kind, "label": label, **extra},
                              actor=self.operator).handle

    def admin(self, op: str, payload: dict[str, Any]):
        return self.db.submit(op, payload, actor=self.operator)

    def auto(self, op: str, payload: dict[str, Any]):
        return self.db.submit(op, payload, actor=self.bot)

    def as_model(self, model: str, op: str, payload: dict[str, Any]):
        return self.db.submit(op, payload, actor=self.harness, via=[self.result.models[model]])

    def _try(self, what: str, fn, *args, meta: dict[str, Any] | None = None):
        try:
            return fn(*args)
        except OpError as exc:
            self.result.problems.append(f"{what}: abgelehnt [{exc.code}] {exc.message}")
            if meta:
                self._fail(meta, "engine_rejected", f"[{exc.code}] {exc.message}")
            return None

    def _fail(self, meta: dict[str, Any], cause: str, detail: str) -> None:
        self.result.failures.append({"case": meta.get("case"), "label": meta.get("label"),
                                     "model": meta.get("model"), "purpose": meta.get("purpose"),
                                     "cause": cause, "detail": detail})

    @staticmethod
    def _cause(err: str) -> str:
        if err.startswith("BUDGET"):
            return "budget"
        if err.startswith("unbrauchbare Antwort"):
            return "unusable_answer"
        for key, cause in (("content_filter", "content_filter"), ("output limit", "output_limit"),
                           ("HTTP", "http_error"), ("Timeout", "network"), ("URLError", "network"),
                           ("OSError", "network")):
            if key in err:
                return cause
        return "technical_other"

    # ── model calls ──────────────────────────────────────────────────────────────────────────

    def _keep(self, model: str, purpose: str, attempt: int, messages: list[dict], text: str,
              spec: dict[str, Any] | None, parse_error: str | None) -> None:
        self.result.responses.append({
            "model": model, "purpose": purpose, "attempt": attempt, "messages": messages,
            "text": text, "parser": spec, "parse_error": parse_error})

    def _ask(self, model: str, messages: list[dict], max_tokens: int, purpose: str, parse,
             spec: dict[str, Any] | None = None):
        """One call plus at most one repair request. Returns (parsed, error). Every answer is
        kept as received (``result.responses``), usable or not."""
        try:
            c = self.client.complete(model, messages, max_tokens, purpose)
            try:
                out = parse(c.text)
                self._keep(model, purpose, 1, messages, c.text, spec, None)
                return out, None
            except prompts.AnswerError as exc:
                self._keep(model, purpose, 1, messages, c.text, spec, str(exc))
                msgs2 = prompts.repair(messages, c.text, str(exc))
                c2 = self.client.complete(model, msgs2, max_tokens, purpose + " (Korrektur)")
                try:
                    out = parse(c2.text)
                    self._keep(model, purpose, 2, msgs2, c2.text, spec, None)
                    return out, None
                except prompts.AnswerError as exc2:
                    self._keep(model, purpose, 2, msgs2, c2.text, spec, str(exc2))
                    return None, f"unbrauchbare Antwort: {exc2}"
        except BudgetExceeded as exc:
            return None, f"BUDGET: {exc}"
        except ModelError as exc:
            return None, f"technischer Fehler: {exc}"

    def _parallel(self, jobs: list[tuple]) -> list[tuple]:
        with ThreadPoolExecutor(max_workers=self.cfg.parallel) as ex:
            return list(ex.map(lambda j: self._ask(*j[:5], spec=j[5] if len(j) > 5 else None),
                               jobs))

    def _note_errors(self, keys: list, answers: list[tuple],
                     meta: list[dict[str, Any]] | None = None) -> None:
        for i, (k, (_, err)) in enumerate(zip(keys, answers, strict=True)):
            if err:
                self.result.problems.append(f"{k}: {err}")
                if meta:
                    self._fail(meta[i], self._cause(err), err)
                if err.startswith("BUDGET") and not self.result.stopped:
                    self.result.stopped = "Budgetgrenze erreicht: keine weiteren Aufrufe"

    # ── phase A ──────────────────────────────────────────────────────────────────────────────

    def _prior(self, statements: list[str]) -> list[str]:
        """Earlier claims with a similar wording and failed attempts on them (not embargoed)."""
        from ..canonical import similarity_key
        frozen = access.frozen_basis(self.conn)
        lines = []
        for st in statements:
            for c in self.conn.execute(
                    "SELECT handle, text AS statement, epistemic_status FROM nodes "
                    "WHERE type='claim' AND similarity_key=? ORDER BY created_seq",
                    (similarity_key(st),)):
                if c["handle"] in frozen:
                    continue
                lines.append(f"- {c['handle']}: „{c['statement']}“ (Status: "
                             f"{c['epistemic_status']})")
                for a in self.conn.execute(
                        "SELECT n.handle, n.text AS statement, n.data_json FROM nodes n "
                        "JOIN links l ON l.src=n.handle AND l.rel='ATTEMPTS' "
                        "WHERE l.dst=? AND n.type='attempt' ORDER BY n.created_seq",
                        (c["handle"],)):
                    d = json.loads(a["data_json"] or "{}")
                    if d.get("result") == "failure":
                        lines.append(f"  gescheiterter Weg {a['handle']}: {a['statement']} — "
                                     f"{d.get('failure_cause')}")
        return lines[:20]

    def phase_a(self, cases: list[dict[str, Any]]) -> None:
        for case in cases:
            q = self.admin("create", {"type": "question", "text": case["question"]}).handle
            self.result.questions[case["id"]] = q
            props = case.get("propositions")
            author = None
            if not props:
                if not self.cfg.formulator:
                    self.result.problems.append(f"{case['id']}: keine Aussagen und kein "
                                                "Formulierer konfiguriert")
                    continue
                parsed, err = self._ask(self.cfg.formulator, prompts.formulate(
                    case["question"], self._prior([case["question"]])),
                    self.cfg.max_tokens_formulation, f"{case['id']} Formulierung",
                    prompts.parse_formulation, spec={"parser": "formulation"})
                if err:
                    self._note_errors([f"{case['id']} Formulierung"], [(None, err)])
                    continue
                author = self.cfg.formulator
                self._model(author)
                props = [{"id": f"{case['id']}-{chr(97 + i)}", **p} for i, p in enumerate(parsed)]
            case["_props"] = props
            case["_prior"] = self._prior([p["statement"] for p in props])
            for p in props:
                assumptions = [self.admin("create", {"type": "assumption", "statement": a}).handle
                               for a in p.get("assumptions") or []]
                payload = {"statement": p["statement"], "category": "MODEL",
                           "modality": "hypothesis", "assumptions": assumptions}
                if p.get("scope"):
                    payload["scope"] = p["scope"]
                if author:
                    c = self._try(f"{p['id']} Aussage", self.as_model, author, "claim", payload)
                    if c is None:
                        continue
                    c = c.handle
                    self._try(f"{p['id']} Annahme", self.admin, "accept", {"target": c})
                else:
                    c = self.admin("claim", payload).handle
                self._try(f"{p['id']} Verknüpfung", self.admin, "link",
                          {"src": c, "rel": "ANSWERS", "dst": q})
                rnd = self._try(f"{p['id']} Runde", self.admin, "open_review", {
                    "target": c, "reviewers": [self.result.models[m] for m in self.cfg.reviewers],
                    "dropout_rule": "abort",
                    "task": "Unabhängige Prüfung im autonomen Forschungsdurchlauf"})
                self.items.append({"case": case, "label": p["id"], "handle": c,
                                   "statement": p["statement"], "assumptions": assumptions,
                                   "assumption_texts": p.get("assumptions") or [],
                                   "scope": p.get("scope"), "author": author,
                                   "round": rnd.handle if rnd else None})

    # ── phase B ──────────────────────────────────────────────────────────────────────────────

    def _case_items(self, case: dict[str, Any]) -> list[dict[str, Any]]:
        return [it for it in self.items if it["case"] is case and it["round"]]

    def _task_key(self, rnd: str, mh: str, ttype: str) -> str | None:
        for t in tasks.list_tasks(self.conn, reader=mh):
            if (t["task_type"] == ttype and t["eligible_agents"] == [mh]
                    and t["status"] == "open" and t.get("task_id") is None
                    and tasks.task_pack(self.conn, t["task_key"], reader=mh)["input"].get("round")
                    == rnd):
                return t["task_key"]
        return None

    def _via_task(self, model: str, rnd: str, ttype: str, payload: dict[str, Any], what: str,
                  meta: dict[str, Any] | None = None):
        mh = self.result.models[model]
        key = self._task_key(rnd, mh, ttype)
        if key is None:
            self.result.problems.append(f"{what}: keine offene {ttype}-Aufgabe gefunden")
            if meta:
                self._fail(meta, "no_task", f"keine offene {ttype}-Aufgabe")
            return None
        w = self._try(what, self.as_model, model, "task_claim", {"task": key}, meta=meta)
        if w is None:
            return None
        w = w.handles[0]
        pack = tasks.task_pack(self.conn, w, reader=mh)
        return self._try(what, self.as_model, model, "task_submit", {
            "task": w, "input_hash": pack["input_hash"], "request_id": f"{w}-{mh}",
            "result": {"op": "submit_review", "payload": payload}}, meta=meta)

    def _packet_hash(self, rnd: str) -> str:
        return self.conn.execute("SELECT packet_hash FROM rounds WHERE handle=?",
                                 (rnd,)).fetchone()[0]

    def phase_b(self, cases: list[dict[str, Any]]) -> None:
        jobs, keys = [], []
        for case in cases:
            its = self._case_items(case)
            if not its:
                continue
            props = [{"handle": it["handle"], "label": it["label"],
                      "statement": it["statement"], "assumptions": it["assumption_texts"],
                      "scope": it["scope"]} for it in its]
            msgs = prompts.initial(case, props, case.get("_prior") or [])
            handles = [it["handle"] for it in its]
            for m in self.cfg.reviewers:
                jobs.append((m, msgs, self.cfg.max_tokens_initial, f"{case['id']} Erstbeitrag",
                             lambda t, h=handles: prompts.parse_initial(t, h),
                             {"parser": "initial", "handles": handles}))
                keys.append((case["id"], m))
        answers = self._parallel(jobs)
        self._note_errors([f"{c} {m} Erstbeitrag" for c, m in keys], answers,
                          [{"case": c, "model": m, "purpose": "Erstbeitrag"} for c, m in keys])
        for (cid, m), (parsed, err) in zip(keys, answers, strict=True):
            if parsed is None:
                # no answer is no position: recorded as a technical failure (ADR-0007), so the
                # round can go on with the others and is marked incomplete
                for it in self.items:
                    if it["case"]["id"] == cid and it["round"]:
                        self._try(f"{it['label']} {m} Ausfall", self.auto,
                                  "report_review_failure",
                                  {"round": it["round"], "reviewer": self.result.models[m],
                                   "reason": err or "no usable answer"})
                continue
            self.outputs[(cid, m, "initial")] = parsed
            for it in self.items:
                if it["case"]["id"] != cid or not it["round"]:
                    continue
                a = parsed["items"][it["handle"]]
                self._via_task(m, it["round"], "BLIND_REVIEW", self._initial_payload(it, a),
                               f"{it['label']} {m} Erstgutachten",
                               meta={"case": cid, "label": it["label"], "model": m,
                                     "purpose": "Erstbeitrag"})

    def _initial_payload(self, it: dict[str, Any], a: dict[str, Any]) -> dict[str, Any]:
        # in the blind phase there is no other review to aim at
        objections = [{k: v for k, v in o.items() if k != "against"} for o in a["objections"]]
        if a["verdict"] == "refute" and not objections and not a["counterexamples"]:
            # the model's own reason, filed as its objection (no content is added)
            objections = [{"kind": "other", "severity": "major",
                           "text": a["result"] or a["approach"]}]
        payload: dict[str, Any] = {
            "round": it["round"], "stage": "initial", "verdict": a["verdict"],
            "packet_hash": self._packet_hash(it["round"]),
            "rationale": a["result"] or a["approach"],
            "derivation": {"kind": "own", "steps": a["steps"]} if a["steps"]
            else {"kind": "none"},
            "independence_statement": HARNESS_STATEMENT,
            # a counterexample is filed as a critical objection only if the model itself says
            # the proposition fails; otherwise it is an illustration and stays in the body
            "counterexamples": [{"text": t, "severity": "critical"}
                                for t in a["counterexamples"]] if a["verdict"] == "refute"
            else [],
            "objections": objections,
            "approach": a["approach"], "result": a["result"],
            "assumptions_used": a["assumptions_used"], "uncertainties": a["uncertainties"],
            "abandoned_approaches": a["abandoned"],
        }
        if a["refined_statement"]:
            payload["refined_statement"] = a["refined_statement"]
        if a["counterexamples"] and a["verdict"] != "refute":
            payload["illustrations"] = a["counterexamples"]
        return payload

    def _own_open(self, rnd: str, mh: str) -> list[dict[str, Any]]:
        """This model's own objections in the round that are still open (it may withdraw them)."""
        return [{"handle": o["handle"], "kind": o["kind"], "severity": o["severity"],
                 "text": o["text"]}
                for o in access.visible_objections(self.conn, "round=? AND raised_by=?",
                                                   (rnd, mh), reader=mh)
                if rules.objection_state(self.conn, o["handle"]) == "open"]

    # ── phase C ──────────────────────────────────────────────────────────────────────────────

    def _phase(self, rnd: str) -> str:
        return self.conn.execute("SELECT phase FROM rounds WHERE handle=?", (rnd,)).fetchone()[0]

    def _reviews(self, rnd: str, mh: str, where: str, args: tuple) -> list[dict[str, Any]]:
        return [{"handle": r["handle"], "verdict": r["verdict"], "reviewer": r["reviewer"],
                 "stage": r["stage"], "body": json.loads(r["body_json"])}
                for r in access.visible_reviews(self.conn, f"round=? AND {where}", (rnd, *args),
                                                reader=mh)]

    def _owed(self, rnd: str, mh: str) -> list[dict[str, Any]]:
        out = []
        for o in access.visible_objections(self.conn, "round=? AND raised_by!=?", (rnd, mh),
                                           reader=mh):
            if rules.objection_state(self.conn, o["handle"]) != "open":
                continue
            if self.conn.execute("SELECT 1 FROM objection_responses WHERE objection=? AND "
                                 "responder=?", (o["handle"], mh)).fetchone():
                continue
            out.append({"handle": o["handle"], "kind": o["kind"], "severity": o["severity"],
                        "text": o["text"]})
        return out

    def phase_c(self, cases: list[dict[str, Any]]) -> None:
        for it in self.items:
            if (it["round"] and self._phase(it["round"]) == "blind"
                    and self._try(f"{it['label']} Offenlegung", self.auto, "auto_advance",
                                  {"round": it["round"], "to": "anti_delphi"}) is None):
                    self.result.problems.append(
                        f"{it['label']}: Erstbeiträge unvollständig; Runde {it['round']} bleibt "
                        "blind (zu wenige verwertbare Erstgutachten; menschliche Entscheidung: "
                        "Abbruch oder vorzeitige Offenlegung)")
        active = list(cases)
        for n in range(1, self.cfg.anti_delphi_passes + 1):
            if self.result.stopped:
                break
            if n > 1:
                # a further pass only where the previous one left something to answer or
                # changed a verdict; elsewhere it would cost without new information
                active = [c for c in active if self._second_pass_needed(c)]
                if not active:
                    break
            self._pass(active, n)
        for it in self.items:
            if it["round"] and self._phase(it["round"]) == "anti_delphi":
                self._try(f"{it['label']} Abschluss", self.auto, "auto_advance",
                          {"round": it["round"], "to": "closed"})

    def _second_pass_needed(self, case: dict[str, Any]) -> bool:
        """A second pass only if the first left something to answer or changed a verdict."""
        for it in self._case_items(case):
            if self._phase(it["round"]) != "anti_delphi":
                continue
            for m in self.cfg.reviewers:
                if self._owed(it["round"], self.result.models[m]):
                    return True
            for r in self.conn.execute(
                    "SELECT reviewer, verdict, stage FROM reviews WHERE round=? ORDER BY seq",
                    (it["round"],)):
                first = self.conn.execute(
                    "SELECT verdict FROM reviews WHERE round=? AND reviewer=? AND "
                    "stage='initial'", (it["round"], r["reviewer"])).fetchone()
                if r["stage"] == "revision" and first and first[0] != r["verdict"]:
                    return True
        return False

    def _pass(self, cases: list[dict[str, Any]], n: int) -> None:
        jobs, keys, needs = [], [], []
        for case in cases:
            its = [it for it in self._case_items(case)
                   if self._phase(it["round"]) == "anti_delphi"]
            if not its:
                continue
            for m in self.cfg.reviewers:
                mh = self.result.models[m]
                items, need = [], {}
                for it in its:
                    mine = self._reviews(it["round"], mh, "reviewer=?", (mh,))
                    if not mine:
                        continue
                    initial = self._reviews(it["round"], mh, "reviewer!=? AND stage='initial'",
                                            (mh,))
                    others = list(initial)
                    if n > 1:
                        for o in {r["reviewer"] for r in initial}:
                            rev = self._reviews(it["round"], mh,
                                                "reviewer=? AND stage='revision'", (o,))
                            others += rev[-1:]
                    owed = self._owed(it["round"], mh)
                    items.append({"handle": it["handle"], "label": it["label"],
                                  "statement": it["statement"], "mine": mine[-1],
                                  "others": others, "examine": [r["handle"] for r in initial],
                                  "owed": owed, "own": self._own_open(it["round"], mh)})
                    need[it["handle"]] = {"examine": [r["handle"] for r in initial],
                                          "answer": [o["handle"] for o in owed],
                                          "own": [o["handle"] for o in items[-1]["own"]]}
                if not items:
                    continue
                jobs.append((m, prompts.revision(case, items, n), self.cfg.max_tokens_revision,
                             f"{case['id']} Anti-Delphi {n}",
                             lambda t, nd=need: prompts.parse_revision(t, nd),
                             {"parser": "revision", "need": need}))
                keys.append((case["id"], m))
                needs.append(items)
        answers = self._parallel(jobs)
        self._note_errors([f"{c} {m} Anti-Delphi {n}" for c, m in keys], answers,
                          [{"case": c, "model": m, "purpose": f"Anti-Delphi {n}"}
                           for c, m in keys])
        new_objections, submissions = [], []
        for (cid, m), items, (parsed, _) in zip(keys, needs, answers, strict=True):
            if parsed is None:
                continue
            self.outputs[(cid, m, f"revision{n}")] = parsed
            for item in items:
                r = parsed["items"][item["handle"]]
                rnd = next(it["round"] for it in self.items if it["handle"] == item["handle"])
                payload = self._revision_payload(rnd, item["mine"], r)
                what = f"{item['label']} {m} Revision {n}"
                if r["verdict"] == "refute" and not self._has_reason(rnd, m, r):
                    # a refute needs a reason on record (Alexandria V.6): the model's own new
                    # objection, or else its own verdict reason, travels with the revision
                    # (no content is added; as for the initial review)
                    o = (dict(r["new_objections"].pop(0)) if r["new_objections"] else
                         {"kind": "other", "severity": "major",
                          "text": r["verdict_reason"] or r["rationale"]})
                    if o.get("against") and not self.conn.execute(
                            "SELECT 1 FROM reviews WHERE handle=? AND round=?",
                            (o["against"], rnd)).fetchone():
                        o.pop("against")
                    payload["objections"] = [o]
                submissions.append((m, rnd, payload, what,
                                    {"case": cid, "label": item["label"], "model": m,
                                     "purpose": f"Anti-Delphi {n}"}))
                new_objections += [(m, item["handle"], rnd, o) for o in r["new_objections"]]
        # every revision of this pass is checked against the same information state: the
        # engine does not let an objection raised with a revision of this pass bind the others
        # (ADR-0008 §2), so the order of submission does not matter
        for m, rnd, payload, what, meta in submissions:
            if n == 1:
                self._via_task(m, rnd, "ANTI_DELPHI", payload, what, meta=meta)
            else:
                self._try(what, self.as_model, m, "submit_review", payload, meta=meta)
        # raised after the pass, so that they bind the next pass rather than this one
        for m, claim, rnd, o in new_objections:
            o = dict(o)
            if o.get("against") and not self.conn.execute(
                    "SELECT 1 FROM reviews WHERE handle=? AND round=?",
                    (o["against"], rnd)).fetchone():
                # a handle the model made up or took from elsewhere: the objection stays, aimed
                # at the claim; the report says so
                self.result.problems.append(f"{claim} {m}: Einwand nannte unbekanntes Gutachten "
                                            f"{o.pop('against')}; gegen die Aussage erhoben")
            self._try(f"{claim} {m} neuer Einwand", self.as_model, m, "raise_objection",
                      {"target": claim, "round": rnd, **o})

    def _has_reason(self, rnd: str, model: str, r: dict[str, Any]) -> bool:
        """Whether a refute of this model already has a reason on record: an own objection not
        withdrawn (counting the withdrawals in this answer) or a concession."""
        mh = self.result.models[model]
        withdrawn = {x["objection"] for x in r["responses"] if x["stance"] == "withdraw"}
        if any(x["stance"] == "concede" for x in r["responses"]):
            return True
        if self.conn.execute(
                "SELECT 1 FROM objection_responses rr JOIN objections o ON o.handle=rr.objection "
                "WHERE o.round=? AND rr.responder=? AND rr.stance='concede'",
                (rnd, mh)).fetchone():
            return True
        return any(o[0] not in withdrawn and rules.objection_state(self.conn, o[0]) != "withdrawn"
                   for o in self.conn.execute(
                       "SELECT handle FROM objections WHERE round=? AND raised_by=?", (rnd, mh)))

    def _revision_payload(self, rnd: str, mine: dict[str, Any], r: dict[str, Any]
                          ) -> dict[str, Any]:
        prev_rationale = mine["body"].get("rationale") or ""
        changed = r["verdict"] != mine["verdict"]
        payload = {
            "round": rnd, "stage": "revision", "verdict": r["verdict"],
            "revises": mine["handle"],
            # unchanged verdict: the earlier rationale stays, the new text is a revision note
            "rationale": (r["rationale"] or r["verdict_reason"]) if changed else prev_rationale,
            "revision_note": r["rationale"],
            "cross_examination": {
                "examined": r["examined"], "weaknesses_sought": r["weaknesses_sought"],
                "counterarguments_considered": r["counterarguments_considered"],
                "common_failure_modes": r["common_failure_modes"],
                "remaining_objections": r["remaining_objections"],
                "verdict_reason": r["verdict_reason"]},
            "responses": r["responses"], "uncertainties": r["uncertainties"],
        }
        if changed:
            payload["change_reason"] = r["change_reason"] or r["verdict_reason"]
        if r["refined_statement"]:
            payload["refined_statement"] = r["refined_statement"]
        return payload

    # ── contributions after the round: attempts, refinements, questions, critique ─────────

    def contributions(self) -> None:
        asked: dict[str, int] = {}
        refined: dict[tuple[str, str], str] = {}
        for (cid, m, _stage), out in sorted(self.outputs.items()):
            q = self.result.questions.get(cid)
            for h, a in out["items"].items():
                it = next(x for x in self.items if x["handle"] == h)
                for ab in a.get("abandoned") or []:
                    r = self._try(f"{it['label']} {m} gescheiterter Weg", self.as_model, m,
                                  "record_attempt", {"target": h, "result": "failure",
                                                     "description": ab["approach"],
                                                     "failure_cause": ab["why_failed"]})
                    if r:
                        self._contrib("gescheiterter Lösungsweg", m, r.handle, ab["approach"], h)
                if a.get("refined_statement"):
                    refined[(m, h)] = a["refined_statement"]   # the latest stage wins
            for text in out.get("open_questions") or []:
                if asked.get(m, 0) >= self.cfg.max_questions_per_model:
                    break
                r = self._try(f"{cid} {m} neue Frage", self.as_model, m, "create",
                              {"type": "question", "text": text})
                if r:
                    asked[m] = asked.get(m, 0) + 1
                    self._contrib("neue Forschungsfrage (Vorschlag)", m, r.handle, text, q)
            if out.get("protocol_critique") and q:
                r = self._try(f"{cid} {m} Verfahrenskritik", self.as_model, m, "annotate",
                              {"target": q, "text": out["protocol_critique"]})
                if r:
                    self._contrib("Kritik am Verfahren", m, r.handle, out["protocol_critique"], q)

        for (m, h), text in refined.items():
            it = next(x for x in self.items if x["handle"] == h)
            payload = {"target": h, "statement": text, "category": "MODEL",
                       "modality": "hypothesis", "assumptions": it["assumptions"]}
            if it["scope"]:
                payload["scope"] = it["scope"]
            try:
                r = self.as_model(m, "refine", payload)
            except OpError as exc:
                if exc.code == "duplicate":
                    # an identical proposal by another model: noted, not a failure, never merged
                    self._contrib("gleichlautende Verfeinerung", m, "", text, h)
                else:
                    self.result.problems.append(
                        f"{it['label']} {m} Verfeinerung: abgelehnt [{exc.code}] {exc.message}")
                continue
            self._contrib("Verfeinerungsvorschlag", m, r.handle, text, h)

    def _contrib(self, kind: str, model: str, handle: str, text: str, about: str | None) -> None:
        self.result.contributions.append({"kind": kind, "model": model, "handle": handle,
                                          "text": text, "about": about})

    # ── phase D ──────────────────────────────────────────────────────────────────────────────

    def phase_d(self) -> None:
        for it in self.items:
            view = query.get(self.conn, it["handle"])
            rnd = it["round"]
            reviews = self._reviews(rnd, None, "1=1", ()) if rnd else []
            per_model = {}
            for m in self.cfg.reviewers:
                mh = self.result.models[m]
                mine = [r for r in reviews if r["reviewer"] == mh]
                per_model[m] = {
                    "initial": next((r for r in mine if r["stage"] == "initial"), None),
                    "final": mine[-1] if mine else None,
                    "revisions": [r for r in mine if r["stage"] == "revision"]}
            objections = [{"handle": o["handle"], "raised_by": self.by_handle.get(
                o["raised_by"], o["raised_by"]), "kind": o["kind"], "severity": o["severity"],
                "text": o["text"], "state": rules.objection_state(self.conn, o["handle"])}
                for o in access.visible_objections(self.conn, "claim=?", (it["handle"],))]
            phase = self._phase(rnd) if rnd else None
            self.result.claims.append({
                "label": it["label"], "handle": it["handle"], "statement": it["statement"],
                "case": it["case"]["id"], "question": it["case"]["question"],
                "author": it["author"], "round": rnd, "phase": phase,
                "status": view["epistemic_status"], "flags": view["flags"],
                "levels": view.get("evidence_levels", {}), "reasons": view["status_reasons"],
                "per_model": per_model, "objections": objections})

    # ── all phases ───────────────────────────────────────────────────────────────────────────

    def run(self, cases: list[dict[str, Any]]) -> RunResult:
        t0 = time.monotonic()
        self.phase_a(cases)
        if not self.result.stopped:
            self.phase_b(cases)
        self.phase_c(cases)
        self.contributions()
        self.phase_d()
        self.result.seconds = time.monotonic() - t0
        return self.result
