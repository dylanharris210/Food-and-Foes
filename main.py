import tkinter as tk
from tkinter import colorchooser
from tkinter import ttk
import tkinter.font as tkfont
import json
import sqlite3
import random

#imports my game data
from game_data import (
    BOSS_ORDER,
    ENEMIES,
    ENEMY_BY_CODE,
    SCORE_PER_MICHELIN_STAR,
    SHOP_POOLS,
    build_run_state,
    describe_owned_upgrades,
    get_stage_config,
)
#imports my game text
from game_text import (
    build_active_effect_lines,
    cycle_complete_message,
    GAME_LOADED_MESSAGE,
    GAME_SAVED_MESSAGE,
    GLOBAL_SCOPE,
    LOGIN_REQUIRED_TO_LOAD_MESSAGE,
    LOGIN_REQUIRED_TO_SAVE_MESSAGE,
    LOGIN_REQUIRED_TO_START_NEW_GAME_MESSAGE,
    NO_SAVE_FOUND_MESSAGE,
    QUESTIONS,
    RUN_FAILED_MESSAGE,
    STARTED_NEW_GAME_MESSAGE,
    build_ingame_lines,
    correct_answer_message,
    incorrect_answer_message,
    run_complete_message,
    stage_cleared_message,
    stage_intro_message,
)

try:
    from PIL import Image, ImageTk
except ModuleNotFoundError:
    Image = None
    ImageTk = None

SHOP_REROLL_COST = 5

class Player:
    def __init__(self):
        self.points = 0
        self.stage = 1

        self.current_question = None
        self.current_enemy = None
        self.current_attack = None
        self.current_value = None

    #objective 7.2
    def start_interaction(self, enemy, level):
        """Pick a question and set up attack/value based on difficulty."""
        self.current_enemy = enemy

        if level.lower() == "easy":
            self.current_attack = "Attack1"
        else:
            self.current_attack = "Attack2"
        self.current_value = 2

        number = random.randint(0, len(QUESTIONS) - 1)
        question, answer, topic = QUESTIONS[number]
        self.current_question = (question, answer, topic)
        return self.current_question

    #objective 6
    #objective 6.1
    def check_answer(self, guess):
        """Return (correct: bool, message: str)."""
        question, answer, topic = self.current_question

        #objective 6.1.1
        if guess.strip().lower() == answer.strip().lower():
            self.points += self.current_value
            return True, correct_answer_message(self.current_value)
        else:
            #objective 6.1.2
            return False, incorrect_answer_message(0)

### DATABASE ###

#objective 4
def init_database():
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")

    #objective 4.1
    #objective 4.1.3
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schools (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_name TEXT UNIQUE NOT NULL
        )
        """
    )

    #objective 4.1
    #objective 4.1.1
    #objective 4.1.2
    #objective 4.1.3
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            password TEXT NOT NULL,
            school_id INTEGER NOT NULL,
            FOREIGN KEY (school_id) REFERENCES schools(id),
            UNIQUE(username, school_id)
        )
        """
    )

    #objective 4.2
    #objective 4.2.1
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS colour_schemes (
            user_id INTEGER PRIMARY KEY,
            primary_colour TEXT NOT NULL,
            secondary_colour TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )

    #objective 4.2
    #objective 4.2.2
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            category TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )

    #objective 4.2
    #objective 4.2.3
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS save_games (
            user_id INTEGER PRIMARY KEY,
            points INTEGER NOT NULL DEFAULT 0,
            stage INTEGER NOT NULL DEFAULT 1,
            current_enemy_code TEXT,
            run_state_json TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )

    cursor.execute("PRAGMA table_info(save_games)")
    save_game_columns = {row[1] for row in cursor.fetchall()}
    legacy_columns = {
        "health",
        "player_enemy_code",
        "player_attack",
        "player_value",
        "current_enemy_hp",
    }
    if legacy_columns.intersection(save_game_columns):
        cursor.execute("ALTER TABLE save_games RENAME TO save_games_legacy")
        cursor.execute(
            """
            CREATE TABLE save_games (
                user_id INTEGER PRIMARY KEY,
                points INTEGER NOT NULL DEFAULT 0,
                stage INTEGER NOT NULL DEFAULT 1,
                current_enemy_code TEXT,
                run_state_json TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        cursor.execute("PRAGMA table_info(save_games_legacy)")
        legacy_existing_columns = {row[1] for row in cursor.fetchall()}
        points_expr = "points" if "points" in legacy_existing_columns else "0"
        stage_expr = "stage" if "stage" in legacy_existing_columns else "1"
        enemy_expr = "current_enemy_code" if "current_enemy_code" in legacy_existing_columns else "NULL"
        run_state_expr = "run_state_json" if "run_state_json" in legacy_existing_columns else "NULL"
        updated_expr = "updated_at" if "updated_at" in legacy_existing_columns else "CURRENT_TIMESTAMP"
        cursor.execute(
            f"""
            INSERT INTO save_games (user_id, points, stage, current_enemy_code, run_state_json, updated_at)
            SELECT
                user_id,
                COALESCE({points_expr}, 0),
                COALESCE({stage_expr}, 1),
                {enemy_expr},
                {run_state_expr},
                COALESCE({updated_expr}, CURRENT_TIMESTAMP)
            FROM save_games_legacy
            """
        )
        cursor.execute("DROP TABLE save_games_legacy")

    conn.commit()
    conn.close()

#adds the pre-generated usernames, passwords, and schools for the users
def seed_data():
    schools = [
        "Hillview Academy",
        "Northgate High",
        "Greenfield School",
        "Riverside College",
        "Oakwood Secondary",
    ]

    students_by_school = {
        "Hillview Academy": [
            ("Alice", "Brown"), ("Mia", "Jones"), ("Noah", "Taylor"), ("Dylan", "Harris"),
            ("Emily", "Smith"), ("Matthew", "Jones"), ("Tim", "Harrison"), ("Curtis", "Blackman")
        ],
        "Northgate High": [
            ("Ethan", "Smith"), ("Olivia", "Clark"), ("Liam", "Wilson"), ("Ava", "Moore"),
            ("James", "Baker"), ("Charlie", "Adams"), ("Michael", "Burns"), ("Jacqueline", "Green")
        ],
        "Greenfield School": [
            ("Sophia", "Lee"), ("Jacob", "White"), ("Isla", "Hall"), ("Leo", "Young"),
            ("Grace", "Matthews"), ("Joe", "Bull"), ("Simon", "Baker"), ("Katherine", "Hart")
        ],
        "Riverside College": [
            ("Grace", "King"), ("Freddie", "Scott"), ("Ella", "Green"), ("Harry", "Baker"),
            ("Zara", "Adams"), ("Aidan", "Prince"), ("Will", "Gates"), ("Ben", "Charles")
        ],
        "Oakwood Secondary": [
            ("Sarah", "Adams"), ("Oscar", "Hill"), ("Chloe", "Turner"), ("Max", "Cooper"),
            ("Lily", "Ward"), ("Jean", "Smith"), ("Steve", "Lewis"), ("Amanda", "Cook")
        ],
    }

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")

    for school_name in schools:
        cursor.execute("INSERT OR IGNORE INTO schools (school_name) VALUES (?)", (school_name,))

    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] > 0:
        conn.close()
        return

    cursor.execute("SELECT id, school_name FROM schools")
    school_rows = cursor.fetchall()
    school_id_map = {name: sid for sid, name in school_rows}

    cursor.execute("SELECT password FROM users")
    used_passwords = {row[0] for row in cursor.fetchall()}

    colours = ["Blue", "Green", "Red", "Yellow", "Pink"]

    def generate_unique_password():
        while True:
            generated_password = f"{random.choice(colours)}{random.randint(1000, 9999)}"
            if generated_password not in used_passwords:
                used_passwords.add(generated_password)
                return generated_password

    def base_username(first, last):
        return (first[0] + last).lower().replace(" ", "")

    def make_unique_username_for_school(base, school_id):
        cursor.execute(
            "SELECT COUNT(*) FROM users WHERE username = ? AND school_id = ?",
            (base, school_id),
        )
        if cursor.fetchone()[0] == 0:
            return base

        suffix_number = 2
        while True:
            candidate = f"{base}{suffix_number}"
            cursor.execute(
                "SELECT COUNT(*) FROM users WHERE username = ? AND school_id = ?",
                (candidate, school_id),
            )
            if cursor.fetchone()[0] == 0:
                return candidate
            suffix_number += 1

    for school_name, students in students_by_school.items():
        school_id = school_id_map[school_name]
        for first, last in students:
            base = base_username(first, last)
            username = make_unique_username_for_school(base, school_id)
            password = generate_unique_password()
            cursor.execute(
                "INSERT INTO users (username, password, school_id) VALUES (?, ?, ?)",
                (username, password, school_id),
            )

    conn.commit()
    conn.close()
def get_school_names():
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("SELECT school_name FROM schools ORDER BY school_name")
    rows = cursor.fetchall()
    conn.close()
    return [r[0] for r in rows]

#objective 1
#objective 1.1
#objective 1.1.2
def authenticate_user(username, password, school_name):
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")

    # Check username, password, and school in one query.
    cursor.execute("""
        SELECT users.id, users.school_id
        FROM users
        JOIN schools ON users.school_id = schools.id
        WHERE users.username = ?
          AND users.password = ?
          AND schools.school_name = ?
    """, (username, password, school_name))

    row = cursor.fetchone()
    conn.close()
    return row

def get_leaderboard_data(selected_scope, limit=6):
    # Get top scores either globally or for one school.
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    #objective 5.2.1
    if selected_scope == GLOBAL_SCOPE:
        cursor.execute("""
            SELECT users.id, users.username, MAX(scores.score) AS best_score, users.school_id
            FROM users
            JOIN scores ON scores.user_id = users.id
            GROUP BY users.id
            ORDER BY best_score DESC
            LIMIT ?
        """, (limit,))
    else:
        #objective 5.2.2
        cursor.execute("""
            SELECT users.id, users.username, MAX(scores.score) AS best_score, users.school_id
            FROM users
            JOIN scores ON scores.user_id = users.id
            JOIN schools ON users.school_id = schools.id
            WHERE schools.school_name = ?
            GROUP BY users.id
            ORDER BY best_score DESC
            LIMIT ?
        """, (selected_scope, limit))

    results = cursor.fetchall()
    conn.close()
    return results

def get_user_rank_and_score(user_id, selected_scope):
    # Find this user's best score and rank in the chosen leaderboard scope.
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    if selected_scope == GLOBAL_SCOPE:
        cursor.execute("SELECT MAX(score) FROM scores WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if not row or row[0] is None:
            conn.close()
            return None
        user_score = row[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT users.id, MAX(scores.score) AS best_score
                FROM users
                JOIN scores ON scores.user_id = users.id
                GROUP BY users.id
            )
            WHERE best_score > ?
        """, (user_score,))
        rank = cursor.fetchone()[0] + 1
        conn.close()
        return rank, user_score

    cursor.execute("SELECT school_id FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    user_school_id = row[0]

    cursor.execute("SELECT id FROM schools WHERE school_name = ?", (selected_scope,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    selected_school_id = row[0]

    if user_school_id != selected_school_id:
        conn.close()
        return None

    cursor.execute("SELECT MAX(score) FROM scores WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row or row[0] is None:
        conn.close()
        return None
    user_score = row[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT users.id, MAX(scores.score) AS best_score
            FROM users
            JOIN scores ON scores.user_id = users.id
            WHERE users.school_id = ?
            GROUP BY users.id
        )
        WHERE best_score > ?
    """, (selected_school_id, user_score))
    rank = cursor.fetchone()[0] + 1

    conn.close()
    return rank, user_score


#objective 6.2.2
def update_user_best_score(user_id, score, category="Food"):
    # Insert first score row, or update only if the new score is higher.
    if user_id is None:
        return False

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, score FROM scores WHERE user_id = ? ORDER BY score DESC, id ASC LIMIT 1",
        (user_id,),
    )
    row = cursor.fetchone()

    if row is None:
        cursor.execute(
            "INSERT INTO scores (user_id, score, category) VALUES (?, ?, ?)",
            (user_id, int(score), category),
        )
        conn.commit()
        conn.close()
        return True

    best_row_id, best_score = row
    if int(score) > int(best_score):
        cursor.execute(
            "UPDATE scores SET score = ?, category = ? WHERE id = ?",
            (int(score), category, best_row_id),
        )
        conn.commit()
        conn.close()
        return True

    conn.close()
    return False

### COLOUR SCHEME ###

def is_valid_hex(colour):
    if not colour.startswith("#"):
        return False
    if len(colour) != 7:
        return False
    try:
        int(colour[1:], 16)
        return True
    except ValueError:
        return False

#objective 14.2.2
def save_colour_scheme(user_id, primary, secondary):
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO colour_schemes (user_id, primary_colour, secondary_colour)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            primary_colour = excluded.primary_colour,
            secondary_colour = excluded.secondary_colour
    """, (user_id, primary, secondary))
    conn.commit()
    conn.close()

def load_colour_scheme(user_id):
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT primary_colour, secondary_colour
        FROM colour_schemes
        WHERE user_id = ?
    """, (user_id,))
    colour_scheme_row = cursor.fetchone()
    conn.close()
    return colour_scheme_row

#objective 15.1.2
def save_game_state(user_id, player, current_enemy_code, current_enemy_hp, run_state=None):
    if user_id is None:
        return False

    stage_value = int(player.stage)
    enemy_code_value = current_enemy_code or player.current_enemy

    # Use run_state values when available.
    if run_state is not None:
        stage_value = int(run_state["current_stage_index"]) + 1
        enemy_code_value = run_state["current_enemy_code"]

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    # Save the row, or update it if this user already has a save.
    cursor.execute(
        """
        INSERT INTO save_games (
            user_id, points, stage, current_enemy_code, run_state_json, updated_at
        )
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
            points = excluded.points,
            stage = excluded.stage,
            current_enemy_code = excluded.current_enemy_code,
            run_state_json = excluded.run_state_json,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            user_id,
            int(player.points),
            stage_value,
            enemy_code_value,
            (json.dumps(run_state) if run_state is not None else None),
        ),
    )
    conn.commit()
    conn.close()
    return True

#objective 15.2
def load_game_state(user_id):
    if user_id is None:
        return None

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    # Load one user's save row.
    cursor.execute(
        """
        SELECT points, stage, current_enemy_code, run_state_json
        FROM save_games
        WHERE user_id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    return {
        "points": row[0],
        "stage": row[1],
        "current_enemy_code": row[2],
        "run_state": (json.loads(row[3]) if row[3] else None),
    }

def delete_game_state(user_id):
    if user_id is None:
        return False

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM save_games WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    return True

### PLACEHOLDER ENTRY ###

class Placeholder_entry(tk.Entry):
    def __init__(self, master, placeholder, is_password=False, **kwargs):
        super().__init__(master, **kwargs)

        self.placeholder = placeholder
        self.is_password = is_password
        self.placeholder_color = "grey"
        self.default_fg_color = "black"

        self.insert(0, placeholder)
        self.config(fg=self.placeholder_color, show="")

        self.bind("<FocusIn>", self._focus_in)
        self.bind("<FocusOut>", self._focus_out)

    def _focus_in(self, event):
        if self.get() == self.placeholder:
            self.delete(0, tk.END)
            self.config(fg=self.default_fg_color)
            if self.is_password:
                self.config(show="*")

    def _focus_out(self, event):
        if not self.get():
            self.insert(0, self.placeholder)
            self.config(fg=self.placeholder_color, show="")

def submit_entries(entries):
    form_data = {}
    for entry in entries:
        field_value = entry.get()
        if field_value != entry.placeholder and field_value != "":
            form_data[entry.placeholder] = field_value
    return form_data

def reset_placeholder_entries(frame: tk.Frame):
    for widget in frame.winfo_children():
        if isinstance(widget, Placeholder_entry):
            widget.delete(0, tk.END)
            widget.insert(0, widget.placeholder)
            widget.config(fg=widget.placeholder_color, show="")

### BASE FRAME ###

class BaseFrame(tk.Frame):
    def __init__(self, parent, controller, center_content=True):
        super().__init__(parent, bg=controller.primary_colour)
        self.controller = controller
        if center_content:
            self.configure_centered_content()

    def configure_centered_content(self):
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0)
        self.grid_columnconfigure(3, weight=0)
        self.grid_columnconfigure(4, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(99, weight=1)

    def place_corner_logo(self, image):
        logo = self.styled_label(image=image)
        logo.place(x=20, y=20, anchor="nw")
        return logo

    def styled_label(self, **kwargs):
        master = kwargs.pop("master", self)
        kwargs.setdefault("bg", self.controller.primary_colour)
        kwargs.setdefault("fg", self.controller.secondary_colour)
        return tk.Label(master, **kwargs)

    def styled_button(self, **kwargs):
        master = kwargs.pop("master", self)
        kwargs.setdefault("bg", self.controller.primary_colour)
        kwargs.setdefault("fg", self.controller.secondary_colour)
        kwargs.setdefault("activebackground", self.controller.primary_colour)
        kwargs.setdefault("activeforeground", self.controller.secondary_colour)
        return tk.Button(master, **kwargs)

    def on_show(self):
        pass

    def show(self):
        self.on_show()
        self.tkraise()


class HoverTip:
    def __init__(self, widget, text_getter):
        self.widget = widget
        self.text_getter = text_getter
        self.tip_window = None
        widget.bind("<Enter>", self.show_tip, add="+")
        widget.bind("<Leave>", self.hide_tip, add="+")

    def show_tip(self, event=None):
        text = self.text_getter()
        if not text:
            return
        self.hide_tip()
        self.tip_window = tk.Toplevel(self.widget)
        self.tip_window.wm_overrideredirect(True)
        tooltip_x = self.widget.winfo_rootx() + 20
        tooltip_y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        self.tip_window.wm_geometry(f"+{tooltip_x}+{tooltip_y}")
        label = tk.Label(
            self.tip_window,
            text=text,
            bg="#fff8dc",
            fg="black",
            bd=1,
            relief="solid",
            padx=8,
            pady=4,
            wraplength=260,
            justify="left",
        )
        label.pack()

    def hide_tip(self, event=None):
        if self.tip_window is not None:
            self.tip_window.destroy()
            self.tip_window = None

### MAIN APP ###

class App(tk.Tk):
    def __init__(self, start_fullscreen=True):
        super().__init__()

        self.current_user_id = None
        self.current_school_id = None
        self.active_frame_class = None
        self.base_window_size = (600, 480)
        self.widget_baselines = {}
        self._responsive_ready = False
        self._resize_after_id = None

        self.title("Opening menu")
        self.geometry("600x480")
        self.minsize(600, 480)
        self.configure(bg="white")
        self.is_fullscreen = False

        self.bind("<F11>", self.toggle_fullscreen)
        self.bind("<Control-Command-f>", self.toggle_fullscreen)
        self.bind("<Escape>", self.exit_fullscreen)
        self.bind("<Configure>", self._on_root_resize)

        self.default_primary_colour = "#FFFFFF"
        self.default_secondary_colour = "#000000"
        self.primary_colour = self.default_primary_colour
        self.secondary_colour = self.default_secondary_colour
        self.last_ingame_message = ""

        self.game_player = Player()
        self.current_enemy = None
        self.current_enemy_hp = 0
        self.run_state = build_run_state()
        self.pending_shop_offers = []
        self.last_run_summary = None

        self.logo_large = None
        self.logo_small = None
        if Image is not None and ImageTk is not None:
            try:
                original_logo = Image.open("logo.png")
                self.logo_large = ImageTk.PhotoImage(original_logo.resize((600, 380)))
                self.logo_small = ImageTk.PhotoImage(original_logo.resize((350, 218)))
            except OSError:
                self.logo_large = None
                self.logo_small = None
        if self.logo_large is None or self.logo_small is None:
            try:
                original_logo = tk.PhotoImage(file="logo.png")
                self.logo_large = original_logo
                self.logo_small = original_logo.subsample(2, 2)
            except tk.TclError:
                self.logo_large = None
                self.logo_small = None

        container = tk.Frame(self, bg="white")
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.frames = {}
        for frame_class in (
            StartFrame, LoginFrame, MainMenuFrame, PlayFrame, CustomiseFrame, LeaderboardFrame, NewGameFrame,
            OverwriteFrame, LoadGameFrame, InGameFrame, SaveGameFrame, OwnedUpgradesFrame, ShopFrame, RunSummaryFrame, QuestionFrame
        ):
            frame = frame_class(container, self)
            self.frames[frame_class] = frame
            frame.grid(row=0, column=0, sticky="nsew")
            frame.grid_remove()

        self.show_frame(StartFrame)
        self.after_idle(self._prepare_responsive_layout)
        if start_fullscreen:
            self.after_idle(self.enter_fullscreen)

    def show_frame(self, frame_class):
        if self.active_frame_class is frame_class:
            return
        if self.active_frame_class is not None:
            self.frames[self.active_frame_class].grid_remove()

        frame = self.frames[frame_class]
        frame.grid()
        self.active_frame_class = frame_class
        frame.show()

    def enter_fullscreen(self, event=None):
        self.attributes("-fullscreen", True)
        self.is_fullscreen = True
        return "break"

    def exit_fullscreen(self, event=None):
        self.attributes("-fullscreen", False)
        self.is_fullscreen = False
        return "break"

    def toggle_fullscreen(self, event=None):
        if self.is_fullscreen:
            return self.exit_fullscreen()
        return self.enter_fullscreen()

    def _prepare_responsive_layout(self):
        for frame in self.frames.values():
            self._record_widget_tree(frame)
        self._responsive_ready = True
        self._apply_responsive_layout(self.winfo_width(), self.winfo_height())

    def _record_widget_tree(self, widget):
        if getattr(widget, "_skip_responsive", False):
            return
        self._record_widget_baseline(widget)
        for child in widget.winfo_children():
            self._record_widget_tree(child)

    def _record_widget_baseline(self, widget):
        grid_info = widget.grid_info()
        if not grid_info:
            return

        baseline = {
            "grid": {
                "padx": self._parse_padding(grid_info.get("padx", 0)),
                "pady": self._parse_padding(grid_info.get("pady", 0)),
                "ipadx": self._safe_int(grid_info.get("ipadx", 0)),
                "ipady": self._safe_int(grid_info.get("ipady", 0)),
            },
            "font": self._font_actual(widget),
            "width": self._widget_int_option(widget, "width"),
            "height": self._widget_int_option(widget, "height"),
        }
        self.widget_baselines[widget] = baseline

    def _on_root_resize(self, event):
        if event.widget is not self or not self._responsive_ready:
            return

        if self._resize_after_id is not None:
            self.after_cancel(self._resize_after_id)
        self._resize_after_id = self.after(
            25,
            lambda new_width=event.width, new_height=event.height: self._apply_responsive_layout(new_width, new_height),
        )

    def _apply_responsive_layout(self, width, height):
        self._resize_after_id = None
        base_w, base_h = self.base_window_size
        scale = min(width / base_w, height / base_h)

        for widget, baseline in list(self.widget_baselines.items()):
            if not widget.winfo_exists():
                continue

            grid = baseline["grid"]
            widget.grid_configure(
                padx=self._scale_padding(grid["padx"], scale),
                pady=self._scale_padding(grid["pady"], scale),
                ipadx=max(0, int(round(grid["ipadx"] * scale))),
                ipady=max(0, int(round(grid["ipady"] * scale))),
            )

            base_font = baseline["font"]
            if base_font is not None:
                scaled_size = max(8, int(round(base_font["size"] * scale)))
                widget.configure(font=self._font_tuple(base_font, scaled_size))

            base_width = baseline["width"]
            if base_width is not None and base_width > 0:
                widget.configure(width=max(1, int(round(base_width * scale))))

            base_height = baseline["height"]
            if base_height is not None and base_height > 0:
                widget.configure(height=max(1, int(round(base_height * scale))))

    def _safe_int(self, value):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return 0

    def _parse_padding(self, value):
        if isinstance(value, (tuple, list)):
            if len(value) == 2:
                return (self._safe_int(value[0]), self._safe_int(value[1]))
            if len(value) == 1:
                parsed_padding = self._safe_int(value[0])
                return (parsed_padding, parsed_padding)
            return (0, 0)

        parts = str(value).split()
        if not parts:
            return (0, 0)
        if len(parts) == 1:
            parsed_padding = self._safe_int(parts[0])
            return (parsed_padding, parsed_padding)
        return (self._safe_int(parts[0]), self._safe_int(parts[1]))

    def _scale_padding(self, padding, scale):
        x = max(0, int(round(padding[0] * scale)))
        y = max(0, int(round(padding[1] * scale)))
        if x == y:
            return x
        return (x, y)

    def _widget_int_option(self, widget, option):
        try:
            return int(float(widget.cget(option)))
        except (tk.TclError, TypeError, ValueError):
            return None

    def _font_actual(self, widget):
        try:
            actual = tkfont.Font(font=widget.cget("font")).actual()
        except tk.TclError:
            return None

        return {
            "family": actual.get("family", "TkDefaultFont"),
            "size": abs(int(actual.get("size", 10))),
            "weight": actual.get("weight", "normal"),
            "slant": actual.get("slant", "roman"),
            "underline": int(actual.get("underline", 0)),
            "overstrike": int(actual.get("overstrike", 0)),
        }

    def _font_tuple(self, actual, size):
        styles = []
        if actual["weight"] == "bold":
            styles.append("bold")
        if actual["slant"] == "italic":
            styles.append("italic")
        if actual["underline"]:
            styles.append("underline")
        if actual["overstrike"]:
            styles.append("overstrike")
        return (actual["family"], size, *styles)

    def apply_theme(self):
        for frame in self.frames.values():
            self._apply_theme_to_widget(frame)

    def _apply_theme_to_widget(self, widget):
        if not isinstance(widget, tk.Text):
            try:
                widget.configure(bg=self.primary_colour)
            except tk.TclError:
                pass

        if isinstance(widget, (tk.Label, tk.Entry, tk.Button, tk.Frame)):
            try:
                widget.configure(bg=self.primary_colour, fg=self.secondary_colour)
            except tk.TclError:
                try:
                    widget.configure(bg=self.primary_colour)
                except tk.TclError:
                    pass

        if isinstance(widget, tk.Button):
            try:
                widget.configure(
                    activebackground=self.primary_colour,
                    activeforeground=self.secondary_colour,
                )
            except tk.TclError:
                pass

        for child in widget.winfo_children():
            self._apply_theme_to_widget(child)

    def login(self, username, password, school_name):
        result = authenticate_user(username, password, school_name)
        #objective 1.2
        #objective 1.2.2
        if not result:
            return False

        user_id, school_id = result
        self.current_user_id = user_id
        self.current_school_id = school_id

        scheme = load_colour_scheme(user_id)
        if scheme:
            self.primary_colour, self.secondary_colour = scheme
        else:
            self.primary_colour = self.default_primary_colour
            self.secondary_colour = self.default_secondary_colour

        self.apply_theme()
        self.show_frame(MainMenuFrame)
        return True

    def logout(self):
        self.current_user_id = None
        self.current_school_id = None

        self.primary_colour = self.default_primary_colour
        self.secondary_colour = self.default_secondary_colour

        self.apply_theme()
        self.show_frame(StartFrame)

    def save_current_game(self):
        if self.current_user_id is None:
            return False, LOGIN_REQUIRED_TO_SAVE_MESSAGE

        #objective 15.1
        save_game_state(
            self.current_user_id,
            self.game_player,
            self.current_enemy,
            self.current_enemy_hp,
            self.build_save_run_state(),
        )
        return True, GAME_SAVED_MESSAGE

    def load_saved_game(self):
        if self.current_user_id is None:
            return False, LOGIN_REQUIRED_TO_LOAD_MESSAGE

        state = load_game_state(self.current_user_id)
        if not state:
            return False, NO_SAVE_FOUND_MESSAGE

        #objective 15.2.1
        #objective 15.2.2
        player = self.game_player
        player.points = int(state["points"])
        player.current_question = None
        if not state.get("run_state"):
            return False, "Saved game is from an older version. Start a new game."

        self.run_state = self.merge_run_state(state["run_state"])
        player.stage = self.run_state["current_stage_index"] + 1
        player.current_enemy = self.run_state["current_enemy_code"]
        player.current_attack = None
        player.current_value = None
        self.current_enemy = self.run_state["current_enemy_code"]
        self.current_enemy_hp = 0
        if self.current_enemy_hp <= 0 and self.current_enemy in ENEMY_BY_CODE:
            self.current_enemy_hp = ENEMY_BY_CODE[self.current_enemy]["hp"]
        self.run_state["current_enemy_code"] = self.current_enemy
        self.run_state["current_stage_name"] = ENEMY_BY_CODE[self.current_enemy]["name"]
        self.pending_shop_offers = list(self.run_state.get("pending_shop_offers", []))

        return True, GAME_LOADED_MESSAGE

    def start_new_game_overwrite(self):
        if self.current_user_id is None:
            return False, LOGIN_REQUIRED_TO_START_NEW_GAME_MESSAGE

        delete_game_state(self.current_user_id)
        self.reset_game_state()
        return True, STARTED_NEW_GAME_MESSAGE

    def reset_game_state(self):
        self.game_player = Player()
        self.initialize_run_state()
        self.last_ingame_message = ""
        self.pending_shop_offers = []

    def initialize_run_state(self):
        self.run_state = build_run_state()
        self.sync_run_stage(self.run_state["current_stage_index"])
        return self.run_state

    def build_save_run_state(self):
        save_state = dict(self.run_state)
        save_state["pending_shop_offers"] = list(self.pending_shop_offers)
        return save_state

    def merge_run_state(self, saved_run_state):
        # Start with default run data, then apply saved values.
        merged_state = build_run_state()
        merged_state.update(saved_run_state)

        current_enemy_code = merged_state.get("current_enemy_code", merged_state["current_enemy_code"])
        if current_enemy_code not in ENEMY_BY_CODE:
            current_enemy_code = merged_state["current_enemy_code"]
        if current_enemy_code not in ENEMY_BY_CODE:
            current_enemy_code = BOSS_ORDER[0]
        merged_state["current_enemy_code"] = current_enemy_code
        if current_enemy_code in BOSS_ORDER:
            merged_state["current_stage_index"] = BOSS_ORDER.index(current_enemy_code)
        merged_state["current_stage_name"] = ENEMY_BY_CODE[merged_state["current_enemy_code"]]["name"]

        for key in ("owned_recipes", "owned_customers", "owned_items", "pending_shop_offers"):
            # Make sure these fields are always lists.
            merged_state[key] = list(merged_state.get(key, []))

        return merged_state

    #objective 9.2.2
    def sync_run_stage(self, stage_index=None):
        if stage_index is None:
            stage_index = self.run_state["current_stage_index"]

        # Reset stage values when a new stage starts.
        stage = get_stage_config(stage_index, self.run_state["cycle_number"])
        self.run_state["current_stage_index"] = stage["stage_index"]
        self.run_state["current_enemy_code"] = stage["enemy_code"]
        self.run_state["current_stage_name"] = stage["enemy_name"]
        self.run_state["fight_score"] = 0
        self.run_state["questions_used"] = 0
        self.run_state["target_score"] = stage["target_score"]
        self.run_state["question_limit"] = stage["question_limit"]
        if "Chef Timer" in self.run_state["owned_items"]:
            self.run_state["question_limit"] += 1
        self.run_state["revenue_reward"] = stage["revenue_reward"]
        self.run_state["score_per_correct_answer"] = stage["score_per_correct_answer"]
        self.run_state["score_per_wrong_answer"] = stage["score_per_wrong_answer"]
        self.run_state["correct_answers_this_stage"] = 0
        self.run_state["correct_streak"] = 0
        self.run_state["chefs_hat_ready"] = False
        self.run_state["last_correct_topic"] = None
        self.run_state["shop_rerolls_used"] = 0
        self.run_state["spice_rack_category"] = None
        if "Spice Rack" in self.run_state["owned_items"]:
            categories = ["food safety", "food science", "food nutrition", "food choice"]
            self.run_state["spice_rack_category"] = random.choice(categories)

        self.current_enemy = stage["enemy_code"]
        self.current_enemy_hp = ENEMY_BY_CODE[stage["enemy_code"]]["hp"]
        return stage

    def get_current_stage(self):
        return get_stage_config(self.run_state["current_stage_index"], self.run_state["cycle_number"])

    #objective 11
    #objective 11.1
    def prepare_shop_offers(self, count=3):
        # Only show upgrades the player does not already own.
        available_offers = []
        for category, offers in SHOP_POOLS.items():
            owned_names = set(self.run_state[f"owned_{category}"])
            for offer in offers:
                if offer["name"] in owned_names:
                    continue
                available_offer = dict(offer)
                available_offer["category"] = category
                available_offers.append(available_offer)

        random.shuffle(available_offers)
        self.pending_shop_offers = available_offers[:count]
        if not self.pending_shop_offers:
            self.run_state["shop_rerolls_used"] = 0
        return self.pending_shop_offers

    def reroll_shop_offers(self):
        reroll_cost = SHOP_REROLL_COST
        if (
            "Clean Apron" in self.run_state["owned_items"]
            and self.run_state["shop_rerolls_used"] == 0
        ):
            reroll_cost = 0

        if self.run_state["revenue"] < reroll_cost:
            return False, "Not enough revenue to reroll."

        new_offers = self.prepare_shop_offers()
        if not new_offers:
            self.pending_shop_offers = []
            return False, "No more shop offers available."

        self.run_state["revenue"] -= reroll_cost
        self.run_state["shop_rerolls_used"] += 1
        return True, f"Shop rerolled for {reroll_cost} revenue."

    #objective 11.2
    def purchase_shop_offer(self, offer_index):
        if offer_index < 0 or offer_index >= len(self.pending_shop_offers):
            return False, "No shop offer available."
        offer = self.pending_shop_offers[offer_index]
        #objective 11.2.1
        if self.run_state["revenue"] < offer["price"]:
            return False, "Not enough revenue."

        # Spend revenue and add the bought upgrade.
        self.run_state["revenue"] -= offer["price"]
        owned_key = f"owned_{offer['category']}"
        self.run_state[owned_key].append(offer["name"])
        if offer["category"] == "customers":
            if offer["name"] == "Loyal Customer":
                self.run_state["loyal_customer_active"] = True
            elif "Loyal Customer" in self.run_state["owned_customers"]:
                self.run_state["loyal_customer_active"] = False
        if offer["category"] == "items":
            if offer["name"] == "Chef Timer":
                self.run_state["question_limit"] += 1
            if offer["name"] == "Spice Rack" and self.run_state["spice_rack_category"] is None:
                categories = ["food safety", "food science", "food nutrition", "food choice"]
                self.run_state["spice_rack_category"] = random.choice(categories)
        #objective 11.2.2
        self.pending_shop_offers = []
        return True, f"Bought {offer['name']}."

    #objective 12.1.1
    #objective 12.1.2
    #objective 12.3.1
    #objective 12.3.2
    def get_score_gain_for_question(self, topic):
        # Work out score from base points, bonuses, and multipliers.
        score_gain = self.run_state["score_per_correct_answer"]
        score_multiplier = 1.0

        if "Safety Special" in self.run_state["owned_recipes"] and topic == "food safety":
            score_gain += 1
        if "Science Sampler" in self.run_state["owned_recipes"] and topic == "food science":
            score_gain += 1
        if "Nutrition Guide" in self.run_state["owned_recipes"] and topic == "food nutrition":
            score_gain += 1
        if "Choice Board" in self.run_state["owned_recipes"] and topic == "food choice":
            score_gain += 1
        if "Recipe Binder" in self.run_state["owned_items"]:
            score_gain += len(self.run_state["owned_recipes"])
        if "Rolling Pin" in self.run_state["owned_items"] and self.run_state["questions_used"] == 0:
            score_gain += 1
        if (
            self.run_state["spice_rack_category"] is not None
            and self.run_state["spice_rack_category"] == topic
        ):
            score_gain += 1
        if "Chef's Signature" in self.run_state["owned_recipes"] and self.run_state["questions_used"] == 0:
            score_multiplier *= 2
        if self.run_state["chefs_hat_ready"]:
            score_multiplier *= 3

        return int(round(score_gain * score_multiplier))

    #objective 6.2
    #objective 6.2.1
    def get_combined_score(self):
        return int(self.game_player.points + (self.run_state["michelin_stars"] * SCORE_PER_MICHELIN_STAR))

    #objective 12.2.1
    #objective 12.2.2
    def get_revenue_reward_for_current_stage(self):
        # Work out revenue after customer bonuses and multipliers.
        revenue_reward = self.run_state["revenue_reward"]
        if "Student Table" in self.run_state["owned_customers"]:
            revenue_reward += 5
        if "Food Critic" in self.run_state["owned_customers"]:
            revenue_reward += 10
        if "VIP Investor" in self.run_state["owned_customers"]:
            revenue_reward += 15
        if "Corporate Catering" in self.run_state["owned_customers"]:
            revenue_reward += 2 * len(self.run_state["owned_customers"])

        revenue_multiplier = 1.0
        if self.run_state["loyal_customer_active"]:
            revenue_multiplier *= 2
        if "Safety Inspector" in self.run_state["owned_customers"]:
            revenue_multiplier += 0.1 * self.run_state["safety_inspector_correct_this_cycle"]
        if (
            "Celebrity Diner" in self.run_state["owned_customers"]
            and self.get_current_stage()["is_final_stage"]
        ):
            revenue_multiplier *= 2

        return int(round(revenue_reward * revenue_multiplier))

    #objective 9.2
    #objective 9.2.1
    def complete_current_stage(self):
        # Give rewards, then move to the next stage or next cycle.
        stage = get_stage_config(self.run_state["current_stage_index"], self.run_state["cycle_number"])
        revenue_reward = self.get_revenue_reward_for_current_stage()
        self.run_state["revenue"] += revenue_reward
        self.run_state["run_active"] = False

        if stage["is_final_stage"]:
            self.run_state["michelin_stars"] += 1
            self.run_state["safety_inspector_correct_this_cycle"] = 0
            self.run_state["cycle_number"] += 1
            next_stage = self.sync_run_stage(0)
            return {
                "completed_run": False,
                "completed_cycle": True,
                "message": cycle_complete_message(
                    self.run_state["michelin_stars"],
                    self.run_state["cycle_number"],
                    revenue_reward,
                ),
                "next_stage": next_stage,
            }

        next_stage = self.sync_run_stage(self.run_state["current_stage_index"] + 1)
        return {
            "completed_run": False,
            "completed_cycle": False,
            "message": stage_cleared_message(stage["enemy_name"], revenue_reward),
            "next_stage": next_stage,
        }

    def finish_run(self):
        combined_score = self.get_combined_score()
        update_user_best_score(self.current_user_id, combined_score)
        self.last_run_summary = {
            "michelin_stars": self.run_state["michelin_stars"],
            "cycle_reached": self.run_state["cycle_number"],
            "score": combined_score,
            "revenue": self.run_state["revenue"],
            "recipes": list(self.run_state["owned_recipes"]),
            "customers": list(self.run_state["owned_customers"]),
            "items": list(self.run_state["owned_items"]),
        }
        self.reset_game_state()
        self.show_frame(RunSummaryFrame)

    def choose_enemy_for_level(self, choice):
        difficulty = "easy" if choice == "1" else "hard"
        matching_enemies = [enemy for enemy in ENEMIES if enemy["difficulty"] == difficulty]
        enemy = random.choice(matching_enemies)
        self.current_enemy = enemy["code"]
        self.current_enemy_hp = enemy["hp"]
        return enemy

### FRAMES ###

#objective 2
#objective 2.1
class StartFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.styled_label(
            image=controller.logo_large
        ).grid(row=1, column=2)

        #objective 2.1.1
        self.styled_button(
            text="login",
            font=text,
            width=12,
            height=2,
            command=lambda: controller.show_frame(LoginFrame)
        ).grid(row=2, column=2, pady=10)

        #objective 2.1.2
        self.styled_button(
            text="close",
            font=text,
            width=12,
            height=2,
            command=controller.destroy
        ).grid(row=3, column=2, pady=10)

#objective 1
class LoginFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.entries = []
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Login Page",
            font=title,
            bd=2,
            relief="solid"
        ).grid(row=1, column=2)

        username = Placeholder_entry(self, "username", width=15, bg="white", bd=2, relief="solid")
        username.grid(row=2, column=2, pady=(35, 10))
        self.entries.append(username)

        password = Placeholder_entry(self, "password", is_password=True, width=15, bg="white", bd=2, relief="solid")
        password.grid(row=3, column=2, pady=10)
        self.entries.append(password)

        self.school_var = tk.StringVar(value="")
        self.school_dropdown = ttk.Combobox(
            self,
            textvariable=self.school_var,
            values=get_school_names(),
            state="readonly",
            width=17
        )
        self.school_dropdown.grid(row=4, column=2, pady=10)

        self.error_label = tk.Label(self, text="", fg="red", bg=controller.primary_colour, font=("Comfortaa", 12))
        self.error_label.grid(row=5, column=2)

        def submit():
            data = submit_entries(self.entries)
            school = self.school_var.get().strip()

            #objective 1.1.1
            if not data.get("username") or not data.get("password") or not school:
                self.error_label.config(text="Enter username, password, and school.")
                return

            login_success = controller.login(data["username"], data["password"], school)
            #objective 1.2.1
            if not login_success:
                self.error_label.config(text="Invalid login details.")
            else:
                self.error_label.config(text="")

        self.styled_button(
            text="Enter",
            width=12, height=2,
            command=submit
        ).grid(row=6, column=2, pady=10)

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(StartFrame)
        ).grid(row=7, column=2, pady=10)

    def on_show(self):
        reset_placeholder_entries(self)
        self.school_var.set("")
        self.error_label.config(text="")

#objective 2.2
class MainMenuFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Main Menu",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        #objective 2.2.1
        #objective 2.2.2
        self.styled_button(
            text="Play",
            width=12, height=2,
            command=lambda: controller.show_frame(PlayFrame)
        ).grid(row=2, column=2, pady=10)

        self.styled_button(
            text="Customise",
            width=12, height=2,
            command=lambda: controller.show_frame(CustomiseFrame)
        ).grid(row=3, column=2, pady=10)

        self.styled_button(
            text="Leaderboard",
            width=12, height=2,
            command=lambda: controller.show_frame(LeaderboardFrame)
        ).grid(row=4, column=2, pady=10)

        self.styled_button(
            text="Log Out",
            width=12, height=2,
            command=controller.logout
        ).grid(row=5, column=2, pady=10)

#objective 3
#objective 3.1
class PlayFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Play",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        #objective 3.1.1
        self.styled_button(
            text="New Game",
            width=12, height=2,
            command=lambda: controller.show_frame(NewGameFrame)
        ).grid(row=2, column=2, pady=10)

        #objective 3.1.2
        self.styled_button(
            text="Load Game",
            width=12, height=2,
            command=lambda: controller.show_frame(LoadGameFrame)
        ).grid(row=3, column=2, pady=10)

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(MainMenuFrame)
        ).grid(row=4, column=2, pady=10)

#objective 14
#objective 14.1
class CustomiseFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.entries = {}
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Customise",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        #objective 14.1.1
        self.primary_entry = Placeholder_entry(self, "Background colour", width=15, bg="white", bd=2, relief="solid")
        self.primary_entry.grid(row=2, column=2, pady=(20, 0))
        self.entries["primary"] = self.primary_entry

        self.styled_button(
            text="Pick",
            width=6,
            command=lambda: self.pick_colour(self.primary_entry)
        ).grid(row=2, column=3, padx=10)

        #objective 14.1.2
        self.secondary_entry = Placeholder_entry(self, "Text colour", width=15, bg="white", bd=2, relief="solid")
        self.secondary_entry.grid(row=3, column=2, pady=(20, 0))
        self.entries["secondary"] = self.secondary_entry

        self.styled_button(
            text="Pick",
            width=6,
            command=lambda: self.pick_colour(self.secondary_entry)
        ).grid(row=3, column=3, padx=10)

        self.error_label = tk.Label(self, text="", fg="red", bg=controller.primary_colour, font=("Comfortaa", 12))
        self.error_label.grid(row=4, column=2)

        self.styled_button(
            text="Apply",
            width=12, height=2,
            command=self.submit
        ).grid(row=5, column=2, pady=10)

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(MainMenuFrame)
        ).grid(row=6, column=2, pady=10)

    def pick_colour(self, entry):
        colour = colorchooser.askcolor(title="Choose colour")[1]
        if colour:
            entry.delete(0, tk.END)
            entry.insert(0, colour)
            entry.config(fg="black")

    def submit(self):
        controller = self.controller
        primary = self.entries["primary"].get().strip()
        secondary = self.entries["secondary"].get().strip()

        if (not primary or not secondary or
            primary == "Background colour" or
            secondary == "Text colour"):
            self.error_label.config(text="Please enter a colour in every section")
            return

        #objective 14.2
        #objective 14.2.1
        if not is_valid_hex(primary) or not is_valid_hex(secondary):
            self.error_label.config(text="Invalid hex code entered")
            return

        controller.primary_colour = primary
        controller.secondary_colour = secondary

        controller.apply_theme()
        save_colour_scheme(controller.current_user_id, primary, secondary)
        self.error_label.config(text="")

    def on_show(self):
        controller = self.controller

        self.primary_entry.delete(0, tk.END)
        self.secondary_entry.delete(0, tk.END)

        self.primary_entry.insert(0, controller.primary_colour)
        self.secondary_entry.insert(0, controller.secondary_colour)

        self.primary_entry.config(fg="black")
        self.secondary_entry.config(fg="black")
        self.error_label.config(text="")

#objective 5
#objective 5.1
#objective 5.2
class LeaderboardFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Leaderboard",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        school_list = get_school_names()
        school_list.insert(0, GLOBAL_SCOPE)

        self.school_var = tk.StringVar()
        self.dropdown = ttk.Combobox(self,
            textvariable=self.school_var,
            values=school_list,
            state="readonly",
            width=20
        )
        self.dropdown.grid(row=2, column=2, pady=10)
        self.dropdown.bind("<<ComboboxSelected>>", self.update_leaderboard)

        #objective 5.1.1
        self.table = ttk.Treeview(self,
            columns=("Position", "Username", "Score"),
            show="headings",
            height=6
        )
        self.table.grid(row=3, column=2, pady=10)

        self.table.heading("Position", text="Pos")
        self.table.heading("Username", text="Username")
        self.table.heading("Score", text="Score")

        self.table.column("Position", width=50, anchor="center")
        self.table.column("Username", width=140, anchor="w")
        self.table.column("Score", width=80, anchor="e")

        #objective 5.1.2
        self.table.tag_configure("you", background="#e4e132")

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(MainMenuFrame)
        ).grid(row=4, column=2, pady=10)

    def on_show(self):
        #objective 5.2.1
        self.school_var.set(GLOBAL_SCOPE)
        self.update_leaderboard()

    def update_leaderboard(self, event=None):
        for row in self.table.get_children():
            self.table.delete(row)

        selected_scope = self.school_var.get().strip()
        top_six_entries = get_leaderboard_data(selected_scope, limit=6) or []

        if not top_six_entries:
            self.table.insert("", "end", values=("", "No scores yet", ""))
            return

        current_uid = self.controller.current_user_id
        current_school_id = self.controller.current_school_id

        user_in_top_six = any(user_id == current_uid for (user_id, _, _, _) in top_six_entries)

        def display_name_for(user_id, username, school_id):
            if current_school_id is None or school_id != current_school_id:
                return "student"
            if user_id == current_uid:
                return "You"
            return username

        if user_in_top_six:
            for leaderboard_position, (user_id, username, score, school_id) in enumerate(top_six_entries, start=1):
                name = display_name_for(user_id, username, school_id)
                tags = ("you",) if user_id == current_uid and school_id == current_school_id else ()
                self.table.insert("", "end", values=(leaderboard_position, name, score), tags=tags)
            return

        top_five_entries = top_six_entries[:5]
        for leaderboard_position, (user_id, username, score, school_id) in enumerate(top_five_entries, start=1):
            name = display_name_for(user_id, username, school_id)
            self.table.insert("", "end", values=(leaderboard_position, name, score))

        if current_uid:
            result = get_user_rank_and_score(current_uid, selected_scope)
            if result:
                rank, score = result
                self.table.insert("", "end", values=(rank, "You", score), tags=("you",))
            else:
                self.table.insert("", "end", values=("", "", ""))
        else:
            self.table.insert("", "end", values=("", "", ""))

class NewGameFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="New Game",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        self.styled_button(
            text="Start New Game",
            width=12, height=2,
            command=lambda: controller.show_frame(OverwriteFrame)
        ).grid(row=2, column=2, pady=10)

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(PlayFrame)
        ).grid(row=3, column=2, pady=10)

#objective 3.2
class OverwriteFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        #objective 3.2.1
        self.styled_label(
            text="Warning, this will overwrite any previous saves.",
            font=error,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        #objective 3.2.2
        self.styled_button(
            text="Continue",
            width=12, height=2,
            command=self.overwrite_and_continue
        ).grid(row=2, column=2, pady=10)

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(NewGameFrame)
        ).grid(row=3, column=2, pady=10)

        self.error_label = tk.Label(self, text="", fg="red", bg=controller.primary_colour, font=("Comfortaa", 12))
        self.error_label.grid(row=4, column=2)


    def overwrite_and_continue(self):
        is_success, message = self.controller.start_new_game_overwrite()
        if not is_success:
            self.error_label.config(text=message)
            return
        self.error_label.config(text="")
        self.controller.show_frame(InGameFrame)

    def on_show(self):
        self.error_label.config(text="")

class LoadGameFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Load Game",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        self.styled_button(
            text="Load Previous Game",
            width=12, height=2,
            command=self.load_previous_game
        ).grid(row=2, column=2, pady=10)

        self.error_label = tk.Label(self, text="", fg="red", bg=controller.primary_colour, font=("Comfortaa", 12))
        self.error_label.grid(row=3, column=2)

        self.styled_button(
            text="Back",
            width=12, height=2,
            command=lambda: controller.show_frame(PlayFrame)
        ).grid(row=4, column=2, pady=10)

    def load_previous_game(self):
        is_success, message = self.controller.load_saved_game()
        if not is_success:
            self.error_label.config(text=message, fg="red")
            return
        self.error_label.config(text="")
        self.controller.show_frame(InGameFrame)

    def on_show(self):
        self.error_label.config(text="")

#objective 13
#objective 13.1
class InGameFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self._story_after_id = None

        self.panel = tk.Frame(self, bg=controller.primary_colour, bd=1, relief="solid", width=900, height=580)
        self.panel._skip_responsive = True
        self.panel.grid(row=2, column=2, padx=60, pady=10)
        self.panel.grid_propagate(False)
        self.panel.grid_columnconfigure(0, weight=1)
        self.panel.grid_columnconfigure(1, minsize=760)
        self.panel.grid_columnconfigure(2, weight=1)
        self.panel.grid_rowconfigure(0, minsize=90)
        self.panel.grid_rowconfigure(1, minsize=470)

        #objective 15.1.1
        self.save_button = self.styled_button(
            master=self.panel,
            text="Save",
            width=12,
            height=2,
            command=lambda: controller.show_frame(SaveGameFrame)
        )
        self.save_button.grid(row=0, column=1, sticky="ne", padx=20, pady=20)

        #objective 13.1.2
        self.effects_label = tk.Label(
            self.panel,
            text="",
            bg=controller.primary_colour,
            fg="black",
            justify="left",
            anchor="nw",
            wraplength=520,
            font=("Comfortaa", 11),
        )
        self.effects_label.grid(row=0, column=1, sticky="nw", padx=20, pady=20)

        self.story_border = tk.Frame(
            self.panel,
            bg=controller.primary_colour,
            bd=2,
            relief="solid",
            width=760,
            height=430,
        )
        self.story_border.grid(row=1, column=1, padx=20, pady=(0, 20), sticky="n")
        self.story_border.grid_propagate(False)
        self.story_border.grid_columnconfigure(0, weight=1)
        self.story_border.grid_rowconfigure(0, weight=1)

        #objective 13.1.1
        self.story_text = tk.Text(
            self.story_border,
            wrap="word",
            bg="white",
            fg="black",
            bd=0,
            relief="flat",
            font=text
        )
        self.story_text.grid(row=0, column=0, padx=18, pady=18, sticky="nsew")
        self.story_text.config(state="disabled")

        self.choice_button = self.styled_button(
            text="Question",
            width=12,
            height=2,
            command=self.submit_choice
        )
        self.choice_button.grid(row=3, column=2, pady=(10, 10))

        #objective 13.2
        self.styled_button(
            text="Owned Upgrades",
            width=14,
            height=2,
            command=lambda: controller.show_frame(OwnedUpgradesFrame)
        ).grid(row=4, column=2, pady=(0, 10))

    def on_show(self):
        self._cancel_story_queue()
        self.choice_button.config(state="disabled")
        effect_lines = build_active_effect_lines(
            self.controller.run_state,
            self.controller.get_current_stage(),
        )
        if effect_lines:
            self.effects_label.config(text="Active effects:\n" + "\n".join(effect_lines))
        else:
            self.effects_label.config(text="")

        lines = []
        if self.controller.last_ingame_message:
            lines.append(self.controller.last_ingame_message)
            self.controller.last_ingame_message = ""

        lines.append(stage_intro_message(self.controller.get_current_stage()))
        lines.extend(build_ingame_lines(
            self.controller.run_state,
            self.controller.get_combined_score(),
            self.controller.get_current_stage(),
            include_effects=False,
        ))
        self._show_story_lines(lines, self._enable_choice_input)

    def submit_choice(self):
        self.controller.run_state["run_active"] = True
        self.choice_button.config(state="disabled")
        self.controller.show_frame(QuestionFrame)

    def _enable_choice_input(self):
        self.choice_button.config(state="normal")
        self.choice_button.focus_set()

    def _show_story_lines(self, lines, on_complete=None):
        self._clear_story_box()
        self._story_lines = list(lines)
        self._story_complete = on_complete
        self._display_next_story_line()

    def _display_next_story_line(self):
        if not self._story_lines:
            self._story_after_id = None
            if self._story_complete is not None:
                callback = self._story_complete
                self._story_complete = None
                callback()
            return

        self._append_story_line(self._story_lines.pop(0))
        self._story_after_id = self.after(350, self._display_next_story_line)

    def _append_story_line(self, line):
        self.story_text.config(state="normal")
        if self.story_text.index("end-1c") != "1.0":
            self.story_text.insert(tk.END, "\n")
        self.story_text.insert(tk.END, line)
        self.story_text.see(tk.END)
        self.story_text.config(state="disabled")

    def _clear_story_box(self):
        self.story_text.config(state="normal")
        self.story_text.delete("1.0", tk.END)
        self.story_text.config(state="disabled")

    def _cancel_story_queue(self):
        if self._story_after_id is not None:
            self.after_cancel(self._story_after_id)
            self._story_after_id = None

class SaveGameFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)
        self.place_corner_logo(controller.logo_small)

        self.styled_label(
            text="Save Game?",
            font=title,
            bd=2, relief="solid"
        ).grid(row=1, column=2)

        self.styled_button(
            text="Yes",
            width=12, height=2,
            command=self.savegame
        ).grid(row=2, column=2, pady=10)

        self.styled_button(
            text="No",
            width=12, height=2,
            command=lambda: controller.show_frame(InGameFrame)
        ).grid(row=3, column=2)

        self.status_label = tk.Label(self, text="", fg="green", bg=controller.primary_colour, font=("Comfortaa", 12))
        self.status_label.grid(row=4, column=2, pady=(10, 0))

    def savegame(self):
        is_success, message = self.controller.save_current_game()
        self.status_label.config(text=message, fg=("green" if is_success else "red"))
        self.controller.show_frame(PlayFrame)

    def on_show(self):
        self.status_label.config(text="")


#objective 13.2.1
class OwnedUpgradesFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.upgrades_text = tk.Text(
            self,
            wrap="word",
            bg="white",
            fg="black",
            bd=2,
            relief="solid",
            font=error,
            width=42,
            height=14,
        )
        self.upgrades_text.grid(row=2, column=2, pady=(20, 10))
        self.upgrades_text.config(state="disabled")

        self.styled_label(
            text="Owned Upgrades",
            font=title,
            bd=2,
            relief="solid"
        ).grid(row=1, column=2)

        self.styled_button(
            text="Back",
            width=12,
            height=2,
            command=lambda: controller.show_frame(InGameFrame)
        ).grid(row=3, column=2, pady=10)

    def on_show(self):
        #objective 13.2.2
        lines = describe_owned_upgrades(self.controller.run_state)
        self.upgrades_text.config(state="normal")
        self.upgrades_text.delete("1.0", tk.END)
        self.upgrades_text.insert("1.0", "\n".join(lines))
        self.upgrades_text.config(state="disabled")


class ShopFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.status_text = tk.StringVar(value="")
        self.revenue_text = tk.StringVar(value="")
        self.offer_buttons = []
        self.offer_tooltips = []

        self.styled_label(
            text="Shop",
            font=title,
            bd=2,
            relief="solid"
        ).grid(row=1, column=2)

        self.styled_label(
            textvariable=self.revenue_text,
            font=text
        ).grid(row=2, column=2, pady=(20, 10))

        for index in range(3):
            button = self.styled_button(
                text="Sold out",
                width=22,
                height=1,
                command=lambda i=index: self.buy_offer(i)
            )
            button.grid(row=3 + index, column=2, pady=6)
            self.offer_buttons.append(button)
            self.offer_tooltips.append(HoverTip(button, lambda i=index: self._get_offer_tooltip(i)))

        self.styled_button(
            text=f"Reroll ({SHOP_REROLL_COST})",
            width=12,
            height=2,
            command=self.reroll_offers
        ).grid(row=6, column=2, pady=(15, 10))

        self.styled_button(
            text="Skip",
            width=12,
            height=2,
            command=self.skip_offer
        ).grid(row=7, column=2, pady=10)

        self.status_label = tk.Label(
            self,
            textvariable=self.status_text,
            fg="red",
            bg=controller.primary_colour,
            font=("Comfortaa", 12),
        )
        self.status_label.grid(row=8, column=2, pady=(10, 0))

    def on_show(self):
        offers = self.controller.pending_shop_offers or self.controller.prepare_shop_offers()
        self.revenue_text.set(f"Revenue: {self.controller.run_state['revenue']}")
        for index, button in enumerate(self.offer_buttons):
            if index < len(offers):
                offer = offers[index]
                #objective 11.1.1
                button.config(
                    text=f"{offer['name']} ({offer['price']})",
                    state="normal",
                )
            else:
                button.config(text="Sold out", state="disabled")
        self.status_text.set("")

    def buy_offer(self, offer_index):
        is_success, message = self.controller.purchase_shop_offer(offer_index)
        self.status_label.config(fg=("green" if is_success else "red"))
        self.status_text.set(message)
        if is_success:
            self.controller.last_ingame_message = message
            self.controller.show_frame(InGameFrame)

    def skip_offer(self):
        self.controller.pending_shop_offers = []
        self.controller.last_ingame_message = "You left the shop."
        self.controller.show_frame(InGameFrame)

    def reroll_offers(self):
        is_success, message = self.controller.reroll_shop_offers()
        self.status_label.config(fg=("green" if is_success else "red"))
        self.status_text.set(message)
        self.revenue_text.set(f"Revenue: {self.controller.run_state['revenue']}")
        if is_success:
            self.on_show()

    def _get_offer_tooltip(self, offer_index):
        if offer_index >= len(self.controller.pending_shop_offers):
            return ""
        offer = self.controller.pending_shop_offers[offer_index]
        #objective 11.1.2
        return f"{offer['category'].title()}: {offer['effect']}"


class RunSummaryFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.summary_text = tk.StringVar(value="")

        self.styled_label(
            text="Run Summary",
            font=title,
            bd=2,
            relief="solid"
        ).grid(row=1, column=2)

        self.styled_label(
            textvariable=self.summary_text,
            font=error,
            wraplength=420,
            justify="center",
            bd=2,
            relief="solid"
        ).grid(row=2, column=2, pady=(20, 10))

        self.styled_button(
            text="Play Again",
            width=12,
            height=2,
            command=lambda: controller.show_frame(PlayFrame)
        ).grid(row=3, column=2, pady=10)

        self.styled_button(
            text="Main Menu",
            width=12,
            height=2,
            command=lambda: controller.show_frame(MainMenuFrame)
        ).grid(row=4, column=2, pady=10)

    def on_show(self):
        summary = self.controller.last_run_summary or {}
        recipes = ", ".join(summary.get("recipes", [])) or "None"
        customers = ", ".join(summary.get("customers", [])) or "None"
        items = ", ".join(summary.get("items", [])) or "None"
        lines = [
            f"Michelin stars: {summary.get('michelin_stars', 0)}",
            f"Cycle reached: {summary.get('cycle_reached', 1)}",
            f"Score: {summary.get('score', 0)}",
            f"Revenue: {summary.get('revenue', 0)}",
            f"Recipes: {recipes}",
            f"Customers: {customers}",
            f"Items: {items}",
        ]
        self.summary_text.set("\n".join(lines))


class QuestionFrame(BaseFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller)

        self.place_corner_logo(controller.logo_small)

        self._question_text = tk.StringVar(value="")
        self._category_text = tk.StringVar(value="")
        self._feedback_text = tk.StringVar(value="")
        self._answer_text = tk.StringVar(value="")
        self._return_after_id = None

        #objective 7.2.1
        self.styled_label(
            textvariable=self._question_text,
            font=text,
            bd=2,
            relief="solid",
            wraplength=320,
            justify="center"
        ).grid(row=1, column=2)

        #objective 7.2.2
        self.styled_label(
            textvariable=self._category_text,
            font=error,
            bd=2,
            relief="solid"
        ).grid(row=2, column=2, pady=(10, 0))

        self._entry = tk.Entry(
            self,
            textvariable=self._answer_text,
            width=15,
            bg="white",
            bd=2,
            relief="solid"
        )
        self._entry.grid(row=3, column=2, pady=(30, 0))
        self._entry.bind("<Return>", lambda e: self.submit())

        self._feedback_label = tk.Label(
            self,
            textvariable=self._feedback_text,
            fg="red",
            bg=controller.primary_colour,
            font=("Comfortaa", 12)
        )
        self._feedback_label.grid(row=4, column=2, pady=(0, 10))

        self.styled_button(
            text="Enter",
            width=12,
            height=2,
            command=self.submit
        ).grid(row=5, column=2, pady=(0, 10))

    def on_show(self):
        if self._return_after_id is not None:
            self.after_cancel(self._return_after_id)
            self._return_after_id = None

        enemy_code = self.controller.run_state["current_enemy_code"]
        enemy = ENEMY_BY_CODE.get(enemy_code, ENEMIES[0])
        self.controller.current_enemy = enemy["code"]
        if self.controller.current_enemy_hp <= 0:
            self.controller.current_enemy_hp = enemy["hp"]
        self.controller.game_player.start_interaction(enemy["code"], enemy["difficulty"])
        self.controller.game_player.current_value = self.controller.run_state["score_per_correct_answer"]

        question_text, correct_answer, question_topic = self.controller.game_player.current_question

        self._question_text.set(question_text)
        self._category_text.set(f"Category: {question_topic.title()}")
        self._feedback_text.set("")
        self._feedback_label.config(fg="red")
        self._answer_text.set("")
        self._entry.focus_set()

    def submit(self):
        guess = self._answer_text.get().strip()

        if guess == "":
            self._feedback_text.set("Enter an answer.")
            self._feedback_label.config(fg="red")
            return

        question, answer, topic = self.controller.game_player.current_question
        score_gain = self.controller.get_score_gain_for_question(topic)
        self.controller.game_player.current_value = score_gain
        correct, message = self.controller.game_player.check_answer(guess)
        #objective 8.2
        #objective 8.2.2
        self.controller.run_state["questions_used"] += 1
        if correct:
            #objective 8.2.1
            self.controller.run_state["fight_score"] += score_gain
            self.controller.run_state["correct_answers_this_stage"] += 1
            self.controller.run_state["correct_streak"] += 1
            self.controller.run_state["last_correct_topic"] = topic
            if topic == "food safety":
                self.controller.run_state["safety_inspector_correct_this_cycle"] += 1
            if self.controller.run_state["chefs_hat_ready"]:
                self.controller.run_state["chefs_hat_ready"] = False
            elif (
                "Chef's Hat" in self.controller.run_state["owned_items"]
                and self.controller.run_state["correct_streak"] >= 3
            ):
                self.controller.run_state["chefs_hat_ready"] = True
                self.controller.run_state["correct_streak"] = 0
        else:
            self.controller.run_state["correct_streak"] = 0
        #objective 8
        #objective 8.1
        self._feedback_text.set(message)
        self._feedback_label.config(fg=("green" if correct else "red"))
        self.controller.last_ingame_message = message

        # Win if target score is reached.
        if self.controller.run_state["fight_score"] >= self.controller.run_state["target_score"]:
            result = self.controller.complete_current_stage()
            self._feedback_text.set(result["message"])
            self._feedback_label.config(fg="green")
            self.controller.last_ingame_message = result["message"]
            if self._return_after_id is not None:
                self.after_cancel(self._return_after_id)
            if result["completed_run"]:
                self._return_after_id = self.after(1200, self._handle_run_complete)
            else:
                self.controller.prepare_shop_offers()
                self._return_after_id = self.after(800, self._return_to_shop)
            return

        # Lose if question limit is reached first.
        if self.controller.run_state["questions_used"] >= self.controller.run_state["question_limit"]:
            self._feedback_text.set(RUN_FAILED_MESSAGE)
            self._feedback_label.config(fg="red")
            self.controller.last_ingame_message = RUN_FAILED_MESSAGE
            if self._return_after_id is not None:
                self.after_cancel(self._return_after_id)
            self._return_after_id = self.after(1200, self._handle_run_failure)
            return

        if self._return_after_id is not None:
            self.after_cancel(self._return_after_id)
        self._return_after_id = self.after(800, self._return_to_ingame)

    def _return_to_ingame(self):
        self._return_after_id = None
        self.controller.show_frame(InGameFrame)

    def _return_to_shop(self):
        self._return_after_id = None
        self.controller.show_frame(ShopFrame)

    def _handle_run_failure(self):
        self._return_after_id = None
        self.controller.finish_run()

    def _handle_run_complete(self):
        self._return_after_id = None
        self.controller.finish_run()

### DESIGN ###

title = ("Comfortaa", 30)
text = ("Comfortaa", 15)
error = ("Comfortaa", 10)

### RUN ###

if __name__ == "__main__":
    init_database()
    seed_data()

    app = App()
    app.mainloop()
