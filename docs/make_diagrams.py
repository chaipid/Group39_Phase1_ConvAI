"""Generate the architecture diagrams as standalone SVG files (docs/diagrams/*.svg).

Pure standard library so the figures can be regenerated anywhere:  python docs/make_diagrams.py
Colour legend (one colour per team member's module): blue = Member 1 (NLU), green = Member 2
(dialogue + responses), orange = Member 3 (data, rules, tools), pink = Member 4 (interface,
logging, tests/evaluation), grey = external/optional.
"""

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent / "diagrams"
M1, M2, M3, M4, EXT = "#cfe2ff", "#d1e7dd", "#ffe5b4", "#f8d7da", "#e9ecef"
LEGEND = [(M1, "Member 1: NLU"), (M2, "Member 2: dialogue + responses"),
          (M3, "Member 3: data, rules, tools"), (M4, "Member 4: interface, logging, tests"), (EXT, "external / optional")]


class Svg:
    def __init__(self, width: int, height: int, title: str):
        self.w, self.h, self.parts = width, height, []
        self.title = title

    def box(self, x, y, w, h, lines, fill="#fff", dashed=False, bold_first=True, size=12):
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#333"{dash}/>')
        line_h = size + 4
        top = y + h / 2 - (len(lines) - 1) * line_h / 2 + 4
        for i, line in enumerate(lines):
            weight = "bold" if (i == 0 and bold_first) else "normal"
            self.parts.append(
                f'<text x="{x + w / 2}" y="{top + i * line_h}" text-anchor="middle" font-size="{size}" '
                f'font-weight="{weight}">{escape(line)}</text>')

    def text(self, x, y, s, size=12, anchor="start", bold=False, color="#222"):
        weight = ' font-weight="bold"' if bold else ""
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{weight}>{escape(s)}</text>')

    def arrow(self, x1, y1, x2, y2, label="", dashed=False, both=False, label_dx=0, label_dy=-5):
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        start = ' marker-start="url(#arr)"' if both else ""
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#333" stroke-width="1.5"{dash} marker-end="url(#arr)"{start}/>')
        if label:
            self.text((x1 + x2) / 2 + label_dx, (y1 + y2) / 2 + label_dy, label, size=11, anchor="middle", color="#444")

    def poly(self, points, label="", dashed=False, label_at=None):
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        pts = " ".join(f"{x},{y}" for x, y in points)
        self.parts.append(f'<polyline points="{pts}" fill="none" stroke="#333" stroke-width="1.5"{dash} marker-end="url(#arr)"/>')
        if label:
            lx, ly = label_at or points[len(points) // 2]
            self.text(lx, ly, label, size=11, anchor="middle", color="#444")

    def legend(self, x, y):
        for i, (color, label) in enumerate(LEGEND):
            self.parts.append(f'<rect x="{x}" y="{y + i * 20}" width="14" height="14" fill="{color}" stroke="#333"/>')
            self.text(x + 22, y + 12 + i * 20, label, size=11)

    def save(self, name: str):
        OUT.mkdir(exist_ok=True)
        body = "\n".join(self.parts)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
            f'font-family="Arial, Helvetica, sans-serif" role="img" aria-label="{escape(self.title)}">'
            '<defs><marker id="arr" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto-start-reverse">'
            '<path d="M0,0 L10,4 L0,8 z" fill="#333"/></marker></defs>'
            f'<rect width="100%" height="100%" fill="#fff"/>{body}</svg>')
        (OUT / name).write_text(svg, encoding="utf-8")


def high_level():
    s = Svg(1060, 600, "Figure 1: high-level architecture")
    s.box(20, 240, 110, 60, ["User", "(terminal)"], EXT)
    s.box(170, 240, 150, 60, ["CLI", "cli.py"], M4)
    s.box(380, 200, 200, 140, ["Dialogue manager", "dialogue.py", "frame (task + slots)", "pending question", "last_sample_id"], M2)
    s.box(380, 30, 200, 120, ["NLU", "nlu.py + intent_classifier.py", "sanitise, entities, mask", "Naive Bayes intent"], M1)
    s.box(120, 40, 190, 100, ["Language model (selected)", "llm_fallback.py", "reads masked text, labels intent", "host allowlist; unclear => clarify"], EXT, dashed=True, size=11)
    s.box(380, 400, 200, 80, ["Response generation", "nlg.py", "driven by ToolResult.status"], M2)
    s.box(660, 200, 190, 140, ["Tool layer", "tools.py", "validation, transactions", "typed ToolResult", "SUCCESS / SIMULATED /", "FAILED / PENDING_APPROVAL"], M3, size=11)
    s.box(660, 30, 190, 90, ["Rules engine", "rules.py (pure functions)", "custodian, seal, stage order"], M3)
    s.box(660, 400, 190, 80, ["Notifier", "SIMULATED (or unavailable)", "never sends real messages"], M3)
    s.box(900, 200, 140, 140, ["SQLite", "custody.db", "samples, custodians", "custody_events", "requests, incidents"], M3, size=11)
    s.box(20, 530, 1020, 50, ["Structured JSON logging (logging_setup.py): ids, intent, tool status and reason codes only; no raw text, names or secrets"], M4, bold_first=False)
    s.arrow(130, 270, 170, 270, both=True)
    s.arrow(320, 270, 380, 270, "text / reply", both=True)
    s.arrow(480, 200, 480, 150, "parse()", both=True, label_dx=30)
    s.arrow(310, 90, 380, 90, "", dashed=True, both=True)
    s.text(345, 82, "intent label", size=11, anchor="middle", color="#444")
    s.arrow(480, 340, 480, 400, "tool results", label_dx=44)
    s.arrow(580, 270, 660, 270, "tool calls", both=True)
    s.arrow(755, 200, 755, 120, "check_transfer()")
    s.arrow(755, 340, 755, 400, "notify (simulated)")
    s.arrow(850, 270, 900, 270, "SQL", both=True)
    s.legend(870, 40)
    s.save("fig1_high_level_architecture.svg")


def components():
    s = Svg(1240, 520, "Figure 2: component and dependency diagram")
    for y, label in ((30, "Interface"), (140, "Conversation"), (250, "Core services"), (360, "Leaf modules")):
        s.text(20, y + 34, label, size=12, bold=True)
    s.box(380, 30, 190, 60, ["cli.py", "argparse, REPL, --script"], M4)
    s.box(720, 30, 190, 60, ["config.py", "logging_setup.py"], M4)
    s.box(380, 140, 190, 60, ["dialogue.py", "DialogueSession.handle()"], M2)
    s.box(720, 140, 190, 60, ["nlg.py", "render_result()"], M2)
    s.box(120, 250, 190, 60, ["nlu.py", "NLU.parse()"], M1)
    s.box(640, 250, 190, 60, ["tools.py", "CustodyTools"], M3)
    s.box(120, 360, 190, 60, ["intent_classifier.py", "IntentClassifier (NB)"], M1)
    s.box(340, 250, 190, 60, ["llm_fallback.py", "LLMFallback.classify()"], EXT, dashed=True)
    s.box(540, 360, 150, 60, ["rules.py", "check_transfer()"], M3)
    s.box(720, 360, 150, 60, ["db.py", "schema, seed"], M3)
    s.box(380, 450, 340, 50, ["models.py, identifiers.py (shared types and ID formats)"], M3, bold_first=False)
    s.arrow(475, 90, 475, 140, "")
    s.arrow(450, 200, 215, 250, "parse")
    s.arrow(520, 200, 700, 250, "tool calls")
    s.arrow(570, 170, 720, 170, "ToolResult")
    s.arrow(215, 310, 215, 360)
    s.arrow(310, 280, 340, 280, "", dashed=True)
    s.arrow(700, 310, 615, 360)
    s.arrow(780, 310, 795, 360)
    s.text(30, 515, "Arrows = 'imports / calls'. Every module also uses models.py and identifiers.py. llm_only requires the configured model; the classifier is retained as an alternative.", size=11)
    s.legend(980, 30)
    s.save("fig2_component_diagram.svg")


def pipeline():
    s = Svg(1060, 420, "Figure 3: user-to-response pipeline")
    steps = [
        ("1  Sanitise", ["length <= 500", "strip control chars", "reject empty"], M1),
        ("2  Extract entities", ["IDs by regex", "custodian gazetteer", "from/to/actor cues"], M1),
        ("3  Mask entities", ["SAMPLEID, SEALID,", "PERSON, REQNO"], M1),
        ("4  Intent", ["LLM labels intent", "(llm_only); classifier", "is not consulted"], M1),
        ("5  Route", ["pending question?", "slot answer?", "new task?"], M2),
        ("6  Fill slots", ["carry-over, pronouns", "ask only for missing", "clarify ambiguity"], M2),
        ("7  Confirm", ["state-changing tasks", "yes / no"], M2),
        ("8  Tool call", ["validate, transaction,", "rules, audit trail"], M3),
        ("9  Render", ["text from", "ToolResult.status"], M2),
    ]
    for i, (title, lines, fill) in enumerate(steps):
        row, col = divmod(i, 5)
        if row == 1:
            col = 4 - (i - 5)  # second row runs right-to-left so step 6 sits under step 5
        x, y = 20 + col * 205, 40 + row * 170
        s.box(x, y, 185, 100, [title] + lines, fill)
        if i < len(steps) - 1:
            if i == 4:
                s.arrow(x + 92, y + 100, x + 92, y + 170)
            elif row == 0:
                s.arrow(x + 185, y + 50, x + 205, y + 50)
            else:
                s.arrow(x, y + 50, x - 20, y + 50)
    s.text(30, 395, "Every turn is logged (intent, confidence, tool status, reason code). The database is the single source of truth: a reply may only claim what a ToolResult says happened.", size=11)
    s.save("fig3_pipeline.svg")


def transfer_flow():
    s = Svg(1060, 620, "Figure 4: custody-transfer validation and outcomes")
    left = [
        ("Validate formats (sample, seals, IDs)", M3), ("Sample registered?", M3),
        ("rules.check_transfer(): locked? custodian match? seal match?", M3),
        ("receiver active? not already holder? next stage only?", M3),
        ("Any violation?", M3), ("Receiver stage needs approval? (STORAGE)", M3), ("Append event, move sample (one transaction)", M3),
    ]
    for i, (label, fill) in enumerate(left):
        y = 20 + i * 80
        s.box(30, y, 380, 50, [label], fill, bold_first=False)
        if i < len(left) - 1:
            s.arrow(220, y + 50, 220, y + 80, "no" if i == 4 else "", label_dx=14, label_dy=-2)
    s.box(560, 20, 250, 50, ["FAILED INVALID_INPUT / NOT_FOUND"], "#fde2e2", bold_first=False)
    s.arrow(410, 45, 560, 45, "no")
    s.arrow(410, 125, 560, 60, "no")
    s.box(560, 260, 250, 70, ["FAILED + reason codes", "incident rows written", "state unchanged"], "#fde2e2")
    s.arrow(410, 345, 560, 300, "yes")
    s.box(560, 420, 250, 60, ["PENDING_APPROVAL", "request row; custody unchanged"], "#fff3cd")
    s.arrow(410, 425, 560, 440, "yes")
    s.box(560, 520, 250, 60, ["SUCCESS", "custody moved, history appended"], "#d1e7dd")
    s.arrow(410, 545, 560, 550, "no")
    s.box(850, 520, 190, 60, ["Notify receiver", "SIMULATED or FAILED"], "#e2e3f3")
    s.arrow(810, 550, 850, 550)
    s.box(850, 420, 190, 60, ["Supervisor decision", "re-checks all rules"], "#fff3cd")
    s.arrow(810, 450, 850, 450, "later")
    s.arrow(945, 480, 945, 520, "approved")
    s.save("fig4_transfer_flow.svg")


def er_diagram():
    s = Svg(1060, 470, "Figure 5: data model")
    def table(x, y, name, cols):
        s.parts.append(f'<rect x="{x}" y="{y}" width="240" height="{36 + len(cols) * 18}" rx="8" fill="#fff" stroke="#333"/>')
        s.parts.append(f'<rect x="{x}" y="{y}" width="240" height="26" rx="8" fill="{M3}" stroke="#333"/>')
        s.text(x + 120, y + 18, name, size=12, anchor="middle", bold=True)
        for i, col in enumerate(cols):
            s.text(x + 10, y + 46 + i * 18, col, size=11)
    table(20, 20, "custodians", ["PK custodian_id", "name (unique)", "role (COLLECTOR, COURIER,", "     LAB_TECH, ARCHIVIST, SUPERVISOR)", "active"])
    table(400, 20, "samples", ["PK sample_id", "site_code", "seal_id (unique)", "FK current_custodian_id", "stage (FIELD..STORAGE)", "status (ACTIVE, COMPROMISED)", "created_at"])
    table(780, 20, "incidents", ["PK incident_id", "sample_id", "kind (reason code)", "detail", "recorded_at", "(append-only)"])
    table(400, 230, "custody_events (append-only)", ["PK event_id", "FK sample_id", "seq  UNIQUE(sample_id, seq)", "FK from_custodian_id (null at collection)", "FK to_custodian_id", "from_stage, to_stage", "new_seal_id, recorded_at"])
    table(20, 230, "transfer_requests", ["PK request_id", "FK sample_id", "FK from_/to_custodian_id", "presented_seal_id, new_seal_id", "status (PENDING, APPROVED, REJECTED)", "FK decided_by, decided_at", "decision_note"])
    s.arrow(400, 90, 260, 70, "holder")
    s.arrow(520, 196, 520, 230, "1 : many", label_dx=34)
    s.arrow(200, 230, 400, 150, "sample")
    s.arrow(640, 100, 780, 100, "logged against", dashed=True)
    s.save("fig5_data_model.svg")


def dialogue_states():
    s = Svg(1060, 470, "Figure 6: dialogue state and transitions")
    s.box(30, 200, 140, 70, ["Idle", "no draft, no", "pending question"], M2)
    s.box(250, 200, 200, 70, ["Collecting slots", "ask first missing slot,", "never re-ask known ones"], M2)
    s.box(520, 200, 190, 70, ["Awaiting confirmation", "pending = confirm"], M2)
    s.box(780, 200, 160, 70, ["Execute tool", "returns ToolResult"], M3)
    s.box(30, 40, 180, 80, ["Intent check", "pending = intent_check", "confidence 0.35 - 0.6"], M2)
    s.box(250, 340, 200, 80, ["Awaiting pick", "pending = pick_custodian", "ambiguous first name"], M2)
    s.box(780, 340, 160, 70, ["Reply", "from ToolResult status;", "draft cleared"], M2)
    s.arrow(170, 235, 250, 235, "task >= 0.6", label_dy=-8)
    s.arrow(450, 235, 520, 235, "all slots", label_dy=-8)
    s.arrow(710, 235, 780, 235, "yes", label_dy=-8)
    s.arrow(860, 270, 860, 340)
    s.arrow(100, 200, 100, 120, "unsure", label_dx=-28)
    s.arrow(210, 80, 300, 200, "yes", label_dx=-8)
    s.arrow(350, 270, 350, 340, "ambiguous name / answer", both=True, label_dx=118, label_dy=15)
    s.poly([(615, 270), (615, 305), (100, 305), (100, 272)], "no / cancel / user moves on", dashed=True, label_at=(215, 297))
    s.text(30, 455, "Yes/no is honoured only while a question is pending, so a stray 'yes' can never trigger an action. A different task mid-draft replaces the draft.", size=11)
    s.save("fig6_dialogue_states.svg")


if __name__ == "__main__":
    for build in (high_level, components, pipeline, transfer_flow, er_diagram, dialogue_states):
        build()
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))
