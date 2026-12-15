# Food and Foes

<img src="logo.png" alt="Food and Foes logo" width="320">

A revision game for food and nutrition students, built in Python as my A Level Computer Science (AQA) project.

You run a restaurant and fight your way through four food-themed bosses by answering revision questions on food safety, food science, nutrition and food choice. Correct answers build your score. Clearing a stage earns revenue to spend in a shop on upgrades that change how the game plays. Beat the final boss to earn a Michelin star, then start the next cycle with harder targets. How far can you get?

## Features

- **Logins by school** - each student signs in with a username, password and school
- **Leaderboards** - top scores across all schools or within one school, with your own position highlighted
- **Roguelike runs** - four stages per cycle, with difficulty and rewards that increase every cycle
- **Shop with 18 upgrades** in three types (recipes, customers, items) that stack and combine, e.g. bonus score for a question category, revenue multipliers, streak bonuses
- **Save and load** - progress is saved per user and picked up where you left off
- **Custom colour themes** - each user picks their own colours, saved to their account
- **Resizable interface** - layout and text scale with the window, including full screen

## How it's built

- **Python 3.8+** with **Tkinter** for the interface (15 screens, managed by one controller class)
- **SQLite** database with five linked tables (schools, users, scores, save games, colour schemes) using foreign keys and parameterised queries
- **Object-oriented design** - shared screen behaviour lives in a base class that every screen inherits from
- **Game data kept separate from game logic** (`game_data.py`, `game_text.py`), so questions, enemies and balance can be changed without touching the main code
- **28 automated tests** with `unittest`, covering scoring, the shop, stage progression, difficulty scaling and saving/loading

## Running it

1. Install Python 3.8 or newer. Tkinter is included with the standard Windows and macOS installers.
2. Optional: install Pillow for smoother logo scaling:
   ```
   pip install -r requirements.txt
   ```
3. From inside the project folder, run:
   ```
   python main.py
   ```

On first run, the game creates `users.db` and fills it with five sample schools and 40 sample student accounts. Each one gets a randomly generated password. To see the logins, run this from the project folder:

```
python -c "import sqlite3; [print(*r) for r in sqlite3.connect('users.db').execute('SELECT username, password, school_name FROM users JOIN schools ON users.school_id = schools.id')]"
```

Press F11 to switch full screen on or off, and Esc to leave it.

## Running the tests

```
python -m unittest -v
```

## Project structure

| File | What it does |
|---|---|
| `main.py` | Database set-up, game logic and all the screens |
| `game_data.py` | Enemies, stage settings, difficulty scaling and shop upgrades |
| `game_text.py` | Question bank and the messages shown in game |
| `test_main_player.py` | Automated tests |
| `logo.png` | Game logo |

The `#objective` comments in the code refer to the numbered objectives in my project write-up. They show where each requirement is met.

## Known issues

This is the version I submitted, so I've kept it as it was.

- The Corporate Catering upgrade says it gives 10 revenue per customer, but the reward code gives 2 per customer. The test for it didn't catch this, because it works out the expected answer with the same function it's checking.

## What I'd improve next

- Hash passwords instead of storing them as plain text
- Accept close answers (e.g. spelling mistakes or different word order) instead of exact matches only
- Let teachers add their own questions through the app
