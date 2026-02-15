# Math Quiz App

A simple quiz application built with NiceGUI that reads questions from TOML files.

## Features

- **TOML-based questions**: Easy to edit and manage questions
- **Image support**: Questions can include images
- **Question navigation**: Sidebar shows all questions for quick access
- **Visual feedback**: Answered questions are highlighted in green
- **Timer**: 60-second countdown
- **Score review**: See correct/incorrect answers at the end

## Installation

```bash
uv sync
```

## Usage

1. Create or edit `questions.toml` with your questions
2. Run the app:
   ```bash
   python main.py
   ```
3. Open browser at http://localhost:8080

## TOML Format

```toml
[[questions]]
id = 1
question = "What is 2 + 2?"
options = [
    "3",
    "4",
    "5",
    "6"
]
answer = "b"  # a=first option, b=second, c=third, d=fourth

# Optional: include images
[[questions]]
id = 2
question = "What shape is shown in the image?"
image = "images/triangle.png"  # Optional image path
options = [
    "Square",
    "Triangle",
    "Circle",
    "Pentagon"
]
answer = "b"
```

## Sidebar Behavior

The sidebar shows:
- **Start screen**: Quiz information
- **During quiz**: Question numbers (Q1, Q2, etc.)
  - Current question: blue/primary color
  - Answered questions: green
  - Unanswered questions: grey
- **Results screen**: "Results" label

Click any question number to jump directly to that question.
