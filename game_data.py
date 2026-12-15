# Enemy stats used in stage fights.
#objective 9
#objective 9.1
#objective 9.1.1
#objective 9.1.2
ENEMIES = [
    {"code": "bb", "name": "Banana Bandit", "hp": 30, "difficulty": "easy"},
    {"code": "gg", "name": "Granola Golem", "hp": 40, "difficulty": "easy"},
    {"code": "cc", "name": "Cheddar Charger", "hp": 50, "difficulty": "hard"},
    {"code": "oo", "name": "Olive Oracle", "hp": 60, "difficulty": "hard"},
]

ENEMY_BY_CODE = {enemy["code"]: enemy for enemy in ENEMIES}

BOSS_ORDER = ["bb", "gg", "cc", "oo"]

EASY_ENEMY_DAMAGE = 10
HARD_ENEMY_DAMAGE = 5

# Base run values used for every new run.
#objective 10
RUN_TEMPLATE = {
    "stages_per_cycle": 3,
    "miniboss_target_score": 10,
    "miniboss_question_limit": 8,
    "miniboss_revenue_reward": 20,
    "boss_target_score": 18,
    "boss_question_limit": 12,
    "boss_revenue_reward": 40,
    "score_per_correct_answer": 2,
    "score_per_wrong_answer": 0,
}

SCORE_PER_MICHELIN_STAR = 50

# How difficulty and rewards increase as the run goes on.
DIFFICULTY_SCALING = {
    "miniboss_target_increase_per_cycle": 3,
    "boss_target_increase_per_cycle": 4,
    "miniboss_revenue_increase_per_cycle": 5,
    "boss_revenue_increase_per_cycle": 10,
    "miniboss_target_increase_per_stage": 2,
}

# Shop item data grouped by upgrade type.
#objective 12
SHOP_POOLS = {
#objective 12.1
    "recipes": [
        {"name": "Safety Special", "effect": "food safety answers gain +1 score", "price": 10},
        {"name": "Science Sampler", "effect": "food science answers gain +1 score", "price": 10},
        {"name": "Nutrition Guide", "effect": "food nutrition answers gain +1 score", "price": 10},
        {"name": "Choice Board", "effect": "food choice answers gain +1 score", "price": 10},
        {"name": "Chef's Signature", "effect": "the first answer gives x2 score", "price": 35},
    ],
#objective 12.2
    "customers": [
        {"name": "Student Table", "effect": "+5 revenue after each stage win", "price": 15},
        {"name": "Food Critic", "effect": "+10 revenue after each stage win", "price": 20},
        {"name": "VIP Investor", "effect": "+15 revenue after each stage win", "price": 25},
        {"name": "Corporate Catering", "effect": "earn 10 revenue per customer collected after each stage", "price": 20},
        {"name": "Loyal Customer", "effect": "Revenue from stage wins is x2 until another customer is purchased", "price": 20},
        {"name": "Safety Inspector", "effect": "Stage revenue gains +0.1x multiplier per correct food safety answer this cycle", "price": 30},
        {"name": "Celebrity Diner", "effect": "Final boss revenue x2", "price": 20},
    ],
#objective 12.3
    "items": [
        {"name": "Rolling Pin", "effect": "first answer gives +1 score", "price": 15},
        {"name": "Chef Timer", "effect": "+1 question limit in each stage", "price": 15},
        {"name": "Recipe Binder", "effect": "+1 score per recipe collected", "price": 35},
        {"name": "Clean Apron", "effect": "first reroll is free every shop", "price": 10},
        {"name": "Spice Rack", "effect": "a random category receives +1 score each stage", "price": 20},
        {"name": "Chef's Hat", "effect": "after 3 correct answers in a row, the next correct answer gains x3 score", "price": 30},
    ],
}


def get_shop_offer_lookup():
    # Build quick lookup maps for upgrade descriptions.
    lookup = {}
    for category, offers in SHOP_POOLS.items():
        lookup[category] = {offer["name"]: offer for offer in offers}
    return lookup


SHOP_OFFER_LOOKUP = get_shop_offer_lookup()


def describe_owned_upgrades(run_state):
    # Build text lines for the Owned Upgrades screen.
    lines = []
    for category in ("recipes", "customers", "items"):
        owned_names = run_state.get(f"owned_{category}", [])
        if not owned_names:
            lines.append(f"{category.title()}: None")
            continue

        lines.append(f"{category.title()}:")
        for name in owned_names:
            effect = SHOP_OFFER_LOOKUP.get(category, {}).get(name, {}).get("effect", "No description.")
            lines.append(f"- {name}: {effect}")
    return lines


#objective 10.1
#objective 10.2
def get_stage_config(stage_index, cycle_number=1):
    # Build one stage config from stage position and cycle number.
    enemy_code = BOSS_ORDER[stage_index]
    is_final_stage = stage_index == len(BOSS_ORDER) - 1
    cycle_bonus = max(0, cycle_number - 1)
    target_score = (
        RUN_TEMPLATE["boss_target_score"]
        if is_final_stage
        else RUN_TEMPLATE["miniboss_target_score"]
    )
    #objective 10.1.1
    if not is_final_stage:
        target_score += DIFFICULTY_SCALING["miniboss_target_increase_per_stage"] * stage_index
    #objective 10.2.1
    #objective 10.2.2
    if is_final_stage:
        target_score += DIFFICULTY_SCALING["boss_target_increase_per_cycle"] * cycle_bonus
    else:
        target_score += DIFFICULTY_SCALING["miniboss_target_increase_per_cycle"] * cycle_bonus
    #objective 10.1.2
    question_limit = (
        RUN_TEMPLATE["boss_question_limit"]
        if is_final_stage
        else RUN_TEMPLATE["miniboss_question_limit"]
    )
    revenue_reward = (
        RUN_TEMPLATE["boss_revenue_reward"]
        if is_final_stage
        else RUN_TEMPLATE["miniboss_revenue_reward"]
    )
    if is_final_stage:
        revenue_reward += DIFFICULTY_SCALING["boss_revenue_increase_per_cycle"] * cycle_bonus
    else:
        revenue_reward += DIFFICULTY_SCALING["miniboss_revenue_increase_per_cycle"] * cycle_bonus

    return {
        "stage_index": stage_index,
        "stage_number": stage_index + 1,
        "cycle_number": cycle_number,
        "enemy_code": enemy_code,
        "enemy_name": ENEMY_BY_CODE[enemy_code]["name"],
        "is_final_stage": is_final_stage,
        "target_score": target_score,
        "question_limit": question_limit,
        "revenue_reward": revenue_reward,
        "score_per_correct_answer": RUN_TEMPLATE["score_per_correct_answer"],
        "score_per_wrong_answer": RUN_TEMPLATE["score_per_wrong_answer"],
    }


def build_run_state():
    # Create a fresh run state at stage 1.
    first_stage = get_stage_config(0)
    return {
        "run_active": False,
        "cycle_number": 1,
        "michelin_stars": 0,
        "current_stage_index": first_stage["stage_index"],
        "current_enemy_code": first_stage["enemy_code"],
        "current_stage_name": first_stage["enemy_name"],
        "fight_score": 0,
        "questions_used": 0,
        "target_score": first_stage["target_score"],
        "question_limit": first_stage["question_limit"],
        "score_per_correct_answer": first_stage["score_per_correct_answer"],
        "score_per_wrong_answer": first_stage["score_per_wrong_answer"],
        "correct_answers_this_stage": 0,
        "correct_streak": 0,
        "chefs_hat_ready": False,
        "last_correct_topic": None,
        "spice_rack_category": None,
        "safety_inspector_correct_this_cycle": 0,
        "loyal_customer_active": False,
        "shop_rerolls_used": 0,
        "revenue": 0,
        "owned_recipes": [],
        "owned_customers": [],
        "owned_items": [],
    }
