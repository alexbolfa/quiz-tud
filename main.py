from nicegui import ui
import rtoml
import json
from pathlib import Path
from datetime import datetime

ui.add_head_html(
    """
<script>
MathJax = {
  tex: {
    inlineMath: [['$', '$']],
    displayMath: [['$$', '$$']]
  }
};
</script>
<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
""",
    shared=True,
)


def load_exam(toml_file: str = "math_1.toml"):
    file_path = Path("static/questions") / toml_file
    data = rtoml.load(file_path)
    answer_map = {"a": 0, "b": 1, "c": 2, "d": 3}
    exam_name = Path(toml_file).stem
    time_minutes = data.get("time_minutes", 90)
    cover_path = Path(f"static/images/{exam_name}.png")
    cover = str(cover_path) if cover_path.exists() else None
    questions = []
    for q in data["questions"]:
        image_path = Path(f"static/images/{exam_name}_{q['id']}.png")
        questions.append({
            "id": q["id"],
            "question": q["question"],
            "options": q["options"],
            "answer": answer_map.get(q["answer"].lower(), 0),
            "image": str(image_path) if image_path.exists() else None,
        })
    return questions, time_minutes, cover


HISTORY_FILE = Path("data/exam_history.json")


def load_history():
    if not HISTORY_FILE.exists():
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(HISTORY_FILE, "w") as f:
            json.dump({}, f)
        return {}
    with open(HISTORY_FILE) as f:
        return json.load(f)


def save_result(filename: str, score: int, total: int, time_taken: int):
    history = load_history()
    history.setdefault(filename, []).append({
        "date": datetime.now().isoformat(),
        "score": score,
        "total": total,
        "time_taken": time_taken,
        "percentage": round((score / total) * 100, 1),
    })
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


class QuizApp:
    def __init__(self, questions, time_minutes, cover):
        self.questions = questions
        self.time_minutes = time_minutes
        self.cover = cover
        self.page = "start"
        self.question_index = 0
        self.answers = {}
        self.timer_remaining = time_minutes * 60
        self.show_timer = True
        self.selected_file = "math_1.toml"
        self.available_files = sorted(Path("static/questions").glob("*.toml"))
        self.history = load_history()
        self.quiz_start_time = None
        self.timer_obj = None
        self.timer_label = None
        self.file_mtime = None

    def navigate(self, page: str, question_index: int = None):
        self.page = page
        if question_index is not None:
            self.question_index = question_index
        self.content.refresh()
        self.navbar.refresh()
        self.timer_display.refresh()

    def load_selected_file(self, filename: str):
        self.selected_file = filename
        self.questions, self.time_minutes, self.cover = load_exam(filename)
        self.file_mtime = None
        self.history = load_history()
        self.navigate("start")

    def reload_if_changed(self):
        toml_path = Path("static/questions") / self.selected_file
        try:
            mtime = toml_path.stat().st_mtime
        except OSError:
            return
        if self.file_mtime is None:
            self.file_mtime = mtime
            return
        if mtime == self.file_mtime:
            return
        self.file_mtime = mtime
        try:
            self.questions, self.time_minutes, self.cover = load_exam(
                self.selected_file
            )
        except Exception:
            return
        if self.page in ["quiz", "submit"]:
            self.answers = {}
            self.question_index = 0
            self.timer_remaining = self.time_minutes * 60
            ui.notify(
                "Questions reloaded — answers cleared", type="warning", timeout=4000
            )
        else:
            ui.notify("Questions reloaded", type="info", timeout=3000)
        self.content.refresh()
        self.navbar.refresh()
        self.timer_display.refresh()

    def start_quiz(self):
        self.question_index = 0
        self.answers = {}
        self.questions, self.time_minutes, self.cover = load_exam(self.selected_file)
        self.timer_remaining = self.time_minutes * 60
        self.quiz_start_time = datetime.now()
        self.timer_obj.activate()
        self.navigate("quiz")

    def tick(self):
        if self.page != "quiz":
            return
        self.timer_remaining -= 1
        if self.timer_remaining <= 0:
            self.submit()
        elif self.show_timer and self.timer_label:
            try:
                mins, secs = divmod(self.timer_remaining, 60)
                self.timer_label.text = f"{mins:02d}:{secs:02d}"
            except Exception:
                pass

    def submit(self):
        self.timer_obj.deactivate()
        correct = sum(1 for i, q in enumerate(self.questions) if self.answers.get(i) == q["answer"])
        time_taken = int((datetime.now() - self.quiz_start_time).total_seconds()) if self.quiz_start_time else 0
        save_result(self.selected_file, correct, len(self.questions), time_taken)
        self.history = load_history()
        self.navigate("score")

    def retry(self):
        self.timer_obj.deactivate()
        self.navigate("start")


app = QuizApp(*load_exam())


@ui.refreshable
def navbar():
    if app.page in ["quiz", "submit"]:
        with ui.row().classes("w-full items-center gap-3 flex-wrap pl-8"):
            for i, q in enumerate(app.questions):
                is_current = i == app.question_index
                is_answered = i in app.answers
                color = (
                    "primary" if is_current else ("green" if is_answered else "grey")
                )
                ui.button(
                    f"{q['id']}",
                    on_click=lambda idx=i: app.navigate("quiz", idx),
                    color=color,
                ).props(f"{'flat' if not is_current else ''} no-caps dense").classes(
                    "min-w-[36px]"
                )
            ui.space()
            ui.button(
                "Submit", on_click=lambda: app.navigate("submit"), color="green"
            ).props("no-caps")


def render_question_card(q):
    @ui.refreshable
    def render_options():
        with ui.column().classes("w-full"):
            for i, opt in enumerate(q["options"]):
                is_selected = app.answers.get(app.question_index) == i
                with (
                    ui.button(
                        on_click=lambda idx=i: (
                            app.answers.update({app.question_index: idx}),
                            render_options.refresh(),
                            app.navbar.refresh(),
                            ui.run_javascript(
                                "if (window.MathJax) { MathJax.typeset() }"
                            ),
                        )
                    )
                    .props(
                        f"{'color=primary' if is_selected else 'flat'} no-caps align=left"
                    )
                    .classes("w-full mb-2 text-left justify-start")
                ):
                    ui.html(f'<span style="color: black; font-size: 1.1rem;"><strong>{"ABCD"[i]}.</strong> {opt}</span>')

    with ui.card().classes("w-full max-w-2xl mx-auto mt-4 p-6"):
        ui.html(
            f'<div class="text-xl mb-4">{q["question"].replace(chr(10), "<br>")}</div>'
        )
        if q["image"]:
            ui.image(q["image"]).classes("max-w-md mb-4 mx-auto")
        render_options()


@ui.refreshable
def timer_display():
    if app.page == "quiz":
        with ui.row().classes("w-full items-center justify-between"):
            ui.label(
                f"Question {app.question_index + 1} of {len(app.questions)}"
            ).classes("text-lg font-semibold")
            with ui.row().classes("items-center gap-2"):
                if app.show_timer:
                    mins, secs = divmod(app.timer_remaining, 60)
                    app.timer_label = ui.label(f"{mins:02d}:{secs:02d}").classes("text-2xl font-bold")
                ui.button(
                    icon="visibility_off" if app.show_timer else "visibility",
                    on_click=lambda: (
                        setattr(app, "show_timer", not app.show_timer),
                        app.timer_display.refresh(),
                        ui.run_javascript("if (window.MathJax) { MathJax.typeset() }"),
                    ),
                ).props("flat round dense").classes("text-gray-500")


@ui.refreshable
def content():
    if app.page == "start":
        with ui.card().classes("w-full max-w-lg mx-auto mt-12 p-8"):
            ui.label("CSE CST").classes("text-3xl font-bold")
            ui.separator().classes("my-4")

            if app.available_files:
                ui.label("Select Test File:").classes("text-sm font-semibold mb-2")
                file_options = {
                    f.name: f"✓ {f.name} (Best: {max(app.history[f.name], key=lambda x: x['percentage'])['percentage']}%)"
                    if f.name in app.history and app.history[f.name] else f.name
                    for f in app.available_files
                }
                ui.select(
                    options=file_options,
                    value=app.selected_file,
                    on_change=lambda e: app.load_selected_file(e.value)
                ).props("outlined").classes("w-full mb-4")

            if app.cover:
                ui.image(app.cover).classes("max-w-xs mx-auto my-4")
            ui.label(
                f"{len(app.questions)} questions · {app.time_minutes} min"
            ).classes("text-gray-500")
            ui.button("Start Quiz", on_click=app.start_quiz).props("color=primary size=lg no-caps").classes("mt-6")

    elif app.page == "quiz":
        q = app.questions[app.question_index]

        with ui.column().classes("w-full max-w-2xl mx-auto mt-4"):
            render_question_card(q)
            is_last = app.question_index == len(app.questions) - 1
            with ui.row().classes("w-full justify-between mt-6"):
                ui.button(
                    "Previous",
                    on_click=lambda: app.navigate("quiz", app.question_index - 1)
                ).props("flat no-caps").set_visibility(app.question_index > 0)
                ui.button(
                    "Review & Submit" if is_last else "Next",
                    on_click=lambda: app.navigate("submit" if is_last else "quiz", None if is_last else app.question_index + 1)
                ).props(f"no-caps color={'green' if is_last else 'primary'}").classes("ml-auto")

    elif app.page == "submit":
        answered = sum(1 for i in range(len(app.questions)) if i in app.answers)
        with ui.card().classes("w-full max-w-2xl mx-auto mt-8 p-6"):
            ui.label("Review Your Answers").classes("text-2xl font-bold mb-4")
            with ui.row().classes("w-full gap-4 mb-6"):
                with ui.card().classes("flex-1 p-4 bg-green-50"):
                    ui.label("Answered").classes("text-sm text-gray-600")
                    ui.label(str(answered)).classes("text-3xl font-bold text-green-600")
                with ui.card().classes("flex-1 p-4 bg-orange-50"):
                    ui.label("Unanswered").classes("text-sm text-gray-600")
                    ui.label(str(len(app.questions) - answered)).classes("text-3xl font-bold text-orange-600")

            ui.separator().classes("my-4")
            with ui.row().classes("w-full justify-between mt-6"):
                ui.button("Back to Quiz", on_click=lambda: app.navigate("quiz")).props("flat no-caps")
                ui.button("Submit Final Answers", on_click=app.submit).props("no-caps color=green size=lg")

    elif app.page == "score":
        correct = sum(1 for i, q in enumerate(app.questions) if app.answers.get(i) == q["answer"])
        total = len(app.questions)
        with ui.card().classes("w-full max-w-2xl mx-auto mt-8 p-6"):
            ui.label("Quiz Complete!").classes("text-2xl font-bold")
            ui.label(f"{correct} / {total}").classes(f"text-5xl font-bold mt-2 {'text-green-600' if correct == total else 'text-blue-600'}")
            ui.separator().classes("my-4")

            for i, q in enumerate(app.questions):
                user_ans = app.answers.get(i)
                is_correct = user_ans == q["answer"]
                color = "green" if is_correct else "red"
                with ui.card().classes(f"w-full p-4 border-l-4 border-{color}-500 bg-{color}-50"):
                    ui.html(
                        f'<div class="font-semibold">Q{q["id"]}: {q["question"].replace(chr(10), "<br>")}</div>'
                    )
                    if q["image"]:
                        ui.image(q["image"]).classes("max-w-sm mb-2 mx-auto")
                    if user_ans is not None:
                        ui.html(f'<div class="text-{color}-700">Your answer: {q["options"][user_ans]}</div>')
                    else:
                        ui.label("No answer").classes("text-gray-500")
                    if not is_correct:
                        ui.html(f'<div class="text-green-700">Correct answer: {q["options"][q["answer"]]}</div>')

            ui.button("Retry", on_click=app.retry).props("no-caps color=primary").classes("mt-4")

    ui.run_javascript("if (window.MathJax) { MathJax.typeset() }")


@ui.page("/")
def index():
    app.navbar = navbar
    app.content = content
    app.timer_display = timer_display
    app.timer_obj = ui.timer(1.0, app.tick, active=False)
    ui.timer(1.0, app.reload_if_changed)

    with ui.column().classes("w-full p-4"):
        navbar()
        timer_display()
        content()


ui.run(title="CSE CST")
