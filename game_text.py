GLOBAL_SCOPE = "Global (All Schools)"

# Question bank used for all fights.
#objective 7
#objective 7.1
#objective 7.1.1
QUESTIONS = [
    ["What is the safe temperature for a domestic fridge to be below in degrees?", "5", "food safety"],
    ["What colour chopping board is used for raw vegetables?", "green", "food safety"],
    ["What should you do before handling food to ensure hygiene?", "Wash your hands", "food safety"],
    ["What is the maximum time in minutes hot food can be kept at above 63°C before it must be used or discarded?", "120", "food safety"],
    ["Name the bacterium commonly found in undercooked poultry.", "campylobacter", "food safety"],
    ["Name the type of microorganism responsible for most cases of food spoilage.", "bacteria", "food safety"],
#objective 7.1.2
    ["What is syneresis?", "liquid separation", "food science"],
    ["What causes food spoilage?", "microbial activity", "food science"],
    ["Why is iron important?", "prevents anaemia", "food science"],
    ["What is the main nutrient found in meat and fish?", "protein", "food science"],
    ["What vitamin is found in citrus fruits?", "vitamin c", "food science"],
    ["What is the function of protein in the body?", "growth and repair", "food science"],
#objective 7.1.3
    ["Name the three macronutrients.", "carbohydrates, proteins and fats", "food nutrition"],
    ["Which vitamin helps the body absorb Calcium?", "vitamin d", "food nutrition"],
    ["What is the recommended daily intake of fiber for an adult?", "30g", "food nutrition"],
    ["What are 'HBV' proteins?", "high biological value proteins", "food nutrition"],
    ["Name two water-soluble vitamins.", "vitamin b and vitamin c", "food nutrition"],
    ["Which life stage requires the highest intake of Calcium and Iron for bone and blood development?", "adolescence", "food nutrition"],
#objective 7.1.4
    ["Name the sugar found naturally in milk.", "lactose", "food choice"],
    ["What protein must people with Coeliac disease avoid?", "gluten", "food choice"],
    ["What does 'Food Provenance' mean?", "where the food comes from", "food choice"],
    ["What must be clearly highlighted in bold or italics on a food ingredients label by law?", "allergens", "food choice"],
    ["What color board is used for slicing raw fish?", "blue", "food choice"],
    ["What is the safe core temperature for cooked poultry?", "75", "food choice"],
]

LOGIN_REQUIRED_TO_SAVE_MESSAGE = "You must be logged in to save."
LOGIN_REQUIRED_TO_LOAD_MESSAGE = "You must be logged in to load."
LOGIN_REQUIRED_TO_START_NEW_GAME_MESSAGE = "You must be logged in to start a new game."
NO_SAVE_FOUND_MESSAGE = "No saved game found."
GAME_SAVED_MESSAGE = "Game saved."
GAME_LOADED_MESSAGE = "Game loaded."
STARTED_NEW_GAME_MESSAGE = "Started a new game."
RUN_FAILED_MESSAGE = "Service failed. Returning to the play screen..."


# Message after a correct answer.
#objective 8.1.1
def correct_answer_message(points):
    return f"Correct! +{points} score"


# Message after a wrong answer.
#objective 8.1.2
def incorrect_answer_message(points):
    return f"Incorrect. +{points} score"


def stage_intro_message(stage):
    stage_type = "Final Michelin Star stage" if stage["is_final_stage"] else "Miniboss stage"
    return f"{stage_type}: {stage['enemy_name']}"


def stage_cleared_message(enemy_name, revenue_reward):
    return f"{enemy_name} defeated. +{revenue_reward} revenue."


def cycle_complete_message(stars, next_cycle, revenue_reward):
    return (
        f"Olive Oracle defeated. +{revenue_reward} revenue. "
        f"Michelin stars earned: {stars}. Cycle {next_cycle} begins."
    )


def run_complete_message(stars):
    return f"Run over. Michelin stars earned: {stars}."


def build_active_effect_lines(run_state, current_stage):
    # Build a list of effects that are currently active.
    active_effects = []
    if "Safety Special" in run_state["owned_recipes"]:
        active_effects.append("Safety Special: food safety answers +1 score")
    if "Science Sampler" in run_state["owned_recipes"]:
        active_effects.append("Science Sampler: food science answers +1 score")
    if "Nutrition Guide" in run_state["owned_recipes"]:
        active_effects.append("Nutrition Guide: food nutrition answers +1 score")
    if "Choice Board" in run_state["owned_recipes"]:
        active_effects.append("Choice Board: food choice answers +1 score")
    if "Chef Timer" in run_state["owned_items"]:
        active_effects.append("Chef Timer: +1 question limit active")
    if "Rolling Pin" in run_state["owned_items"] and run_state["questions_used"] == 0:
        active_effects.append("Rolling Pin: next correct answer +1 score")
    if "Recipe Binder" in run_state["owned_items"] and run_state["owned_recipes"]:
        active_effects.append(f"Recipe Binder: +{len(run_state['owned_recipes'])} score per correct answer")
    if "Clean Apron" in run_state["owned_items"] and run_state["shop_rerolls_used"] == 0:
        active_effects.append("Clean Apron: next shop reroll is free")
    if "Safety Inspector" in run_state["owned_customers"]:
        multiplier = 1 + (0.1 * run_state["safety_inspector_correct_this_cycle"])
        active_effects.append(f"Safety Inspector revenue multiplier: x{multiplier:.1f}")
    if "Spice Rack" in run_state["owned_items"] and run_state["spice_rack_category"]:
        active_effects.append(f"Spice Rack category bonus: {run_state['spice_rack_category'].title()}")
    if "Chef's Signature" in run_state["owned_recipes"] and run_state["questions_used"] == 0:
        active_effects.append("Chef's Signature: next correct answer x2")
    if "Chef's Hat" in run_state["owned_items"]:
        if run_state["chefs_hat_ready"]:
            active_effects.append("Chef's Hat: next correct answer x3")
        else:
            active_effects.append(f"Chef's Hat streak: {run_state['correct_streak']}/3")
    customer_bonus = 0
    if "Student Table" in run_state["owned_customers"]:
        customer_bonus += 5
    if "Food Critic" in run_state["owned_customers"]:
        customer_bonus += 10
    if "VIP Investor" in run_state["owned_customers"]:
        customer_bonus += 15
    if "Corporate Catering" in run_state["owned_customers"]:
        customer_bonus += 10 * len(run_state["owned_customers"])
    if customer_bonus > 0:
        active_effects.append(f"Stage win revenue bonus: +{customer_bonus}")
    if run_state.get("loyal_customer_active"):
        active_effects.append("Loyal Customer: stage win revenue x2")
    if "Celebrity Diner" in run_state["owned_customers"]:
        if current_stage["is_final_stage"]:
            active_effects.append("Celebrity Diner: final boss revenue x2 active")
        else:
            active_effects.append("Celebrity Diner: final boss revenue x2 later")
    return active_effects


#objective 13.1.1
def build_ingame_lines(run_state, score, current_stage, include_effects=True):
    # Build the text shown in the in-game panel.
    current_progress = f"{run_state['fight_score']}/{run_state['target_score']}"
    question_progress = f"{run_state['questions_used']}/{run_state['question_limit']}"
    lines = [
        f"Michelin stars: {run_state['michelin_stars']}",
        f"Revenue: {run_state['revenue']}",
        f"Score: {score}",
        f"Current stage: {run_state['current_stage_name']}",
        f"Fight score: {current_progress}",
        f"Questions used: {question_progress}",
    ]
    if include_effects:
        active_effects = build_active_effect_lines(run_state, current_stage)
        if active_effects:
            lines.append("Active effects:")
            lines.extend(active_effects)
    lines.append("Click Question to begin or continue this battle.")
    return lines
