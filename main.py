from nicegui import ui
import rtoml
import json
from pathlib import Path
from datetime import datetime

ui.add_head_html("""
<script>
MathJax = {
  tex: {
    inlineMath: [['\\\\(', '\\\\)']],
    displayMath: [['\\\\[', '\\\\]']]
  }
};
</script>
<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
""", shared=True)


def load_questions(toml_file: str = "sample_test.toml"):
    file_path = Path("static/questions") / toml_file
    data = rtoml.load(file_path)
    answer_map = {"a": 0, "b": 1, "c": 2, "d": 3}
    return [
        {
            "id": q["id"],
            "question": q["question"],
            "options": q["options"],
            "answer": answer_map.get(q["answer"].lower(), 0),
            "image": q.get("image"),
        }
        for q in data["questions"]
    ]


def load_history():
    history_file = Path("exam_history.json")
    return json.load(open(history_file)) if history_file.exists() else {}


def save_result(filename: str, score: int, total: int, time_taken: int):
    history = load_history()
    if filename not in history:
        history[filename] = []

    history[filename].append({
        "date": datetime.now().isoformat(),
        "score": score,
        "total": total,
        "time_taken": time_taken,
        "percentage": round((score / total) * 100, 1)
    })

    json.dump(history, open("exam_history.json", "w"), indent=2)


class QuizApp:
    def __init__(self, questions):
        self.questions = questions
        self.page = "start"
        self.question_index = 0
        self.answers = {}
        self.timer_remaining = 90 * 60 
        self.show_timer = True
        self.selected_file = "sample_test.toml"
        self.available_files = sorted(Path("static/questions").glob("*.toml"))
        self.history = load_history()
        self.quiz_start_time = None
        self.timer_obj = None

    def navigate(self, page: str, question_index: int = None):
        self.page = page
        if question_index is not None:
            self.question_index = question_index
        self.content.refresh()
        self.sidebar.refresh()

    def load_selected_file(self, filename: str):
        self.selected_file = filename
        self.questions = load_questions(filename)
        self.history = load_history()
        self.navigate("start")

    def start_quiz(self):
        self.question_index = 0
        self.answers = {}
        self.timer_remaining = 90 * 60
        self.questions = load_questions(self.selected_file)
        self.quiz_start_time = datetime.now()
        self.timer_obj.activate()
        self.navigate("quiz")

    def tick(self):
        if self.page != "quiz":
            return
        self.timer_remaining -= 1
        if self.timer_remaining <= 0:
            self.submit()
        elif self.show_timer:
            mins, secs = divmod(self.timer_remaining, 60)
            ui.run_javascript(f"document.getElementById('quiz-timer')?.textContent = '{mins:02d}:{secs:02d}'")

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


app = QuizApp(load_questions())


@ui.refreshable
def sidebar():
    if app.page in ["quiz", "submit"]:
        ui.label("Questions").classes("text-lg font-bold mb-4")
        for i, q in enumerate(app.questions):
            is_current = i == app.question_index
            is_answered = i in app.answers
            color = "primary" if is_current else ("green" if is_answered else "grey")
            ui.button(
                f"Q{q['id']}",
                on_click=lambda idx=i: app.navigate("quiz", idx),
                color=color
            ).props(f"{'flat' if not is_current else ''} no-caps").classes("w-full mb-1")

        ui.separator().classes("my-4")
        ui.button("Submit", on_click=lambda: app.navigate("submit"), color="green").props("no-caps").classes("w-full")

    elif app.page == "start":
        ui.label("Quiz App").classes("text-lg font-bold mb-4")
        ui.label(f"{len(app.questions)} Questions").classes("text-gray-600")
        if app.selected_file:
            ui.label(app.selected_file).classes("text-xs text-gray-500 mt-1")
    elif app.page == "score":
        ui.label("Results").classes("text-lg font-bold mb-4")


def render_question_card(q):
    with ui.card().classes("w-full max-w-2xl mx-auto mt-4 p-6"):
        ui.html(f'<div class="text-xl mb-4">{q["question"]}</div>')
        if q["image"]:
            ui.image(q["image"]).classes("max-w-md mb-4")

        with ui.column().classes("w-full"):
            for i, opt in enumerate(q["options"]):
                is_selected = app.answers.get(app.question_index) == i
                with ui.button(
                    on_click=lambda idx=i: (app.answers.update({app.question_index: idx}), app.content.refresh())
                ).props(f"{'color=primary' if is_selected else 'flat'} no-caps align=left").classes("w-full mb-2 text-left justify-start"):
                    ui.html(f'<span style="color: black; font-size: 1.1rem;"><strong>{"ABCD"[i]}.</strong> {opt}</span>')


@ui.refreshable
def content():
    if app.page == "start":
        with ui.card().classes("w-full max-w-lg mx-auto mt-12 p-8"):
            ui.label("CSE CST").classes("text-3xl font-bold")
            ui.label("Test your mathematical skills").classes("text-lg text-gray-600 mt-2")
            ui.separator().classes("my-4")

            if app.available_files:
                ui.label("Select Question File:").classes("text-sm font-semibold mb-2")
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

            ui.label(f"{len(app.questions)} questions · 1 hour").classes("text-gray-500")
            ui.button("Start Quiz", on_click=app.start_quiz).props("color=primary size=lg no-caps").classes("mt-6")

    elif app.page == "quiz":
        q = app.questions[app.question_index]
        with ui.row().classes("w-full items-center justify-between"):
            ui.label(f"Question {app.question_index + 1} of {len(app.questions)}").classes("text-lg font-semibold")
            with ui.row().classes("items-center gap-2"):
                if app.show_timer:
                    mins, secs = divmod(app.timer_remaining, 60)
                    ui.html(f'<div id="quiz-timer" class="text-2xl font-bold">{mins:02d}:{secs:02d}</div>')
                ui.button(
                    icon="visibility_off" if app.show_timer else "visibility",
                    on_click=lambda: (setattr(app, "show_timer", not app.show_timer), app.content.refresh())
                ).props("flat round dense").classes("text-gray-500")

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
                    ui.html(f'<div class="font-semibold">Q{q["id"]}: {q["question"]}</div>')
                    if q["image"]:
                        ui.image(q["image"]).classes("max-w-sm mb-2")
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
    app.sidebar = sidebar
    app.content = content
    app.timer_obj = ui.timer(1.0, app.tick, active=False)

    with ui.left_drawer(value=True, fixed=True).props("width=150 bordered").classes("p-4"):
        sidebar()
    with ui.column().classes("w-full p-6"):
        content()


ui.run(title="CSE CST")
