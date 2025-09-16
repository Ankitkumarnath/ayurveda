import json
import os
from datetime import datetime
from typing import Dict


class AyurvedicDietAnalyzer:
    # --------------------------
    # Core calculation functions
    # --------------------------
    def calculate_bmr(self, weight: float, height: float, age: int, gender: str) -> float:
        """Calculate Basal Metabolic Rate (Mifflin-St Jeor Equation)."""
        if gender.lower() in ['male', 'm']:
            return 10 * weight + 6.25 * height - 5 * age + 5
        return 10 * weight + 6.25 * height - 5 * age - 161

    def calculate_tdee(self, bmr: float, activity_level: str) -> float:
        """Calculate Total Daily Energy Expenditure."""
        activity_multipliers = {
            'sedentary': 1.2,
            'light': 1.375,
            'moderate': 1.55,
            'active': 1.725,
            'very active': 1.9
        }
        return bmr * activity_multipliers.get(activity_level.lower(), 1.55)

    def compute_bmi(self, weight: float, height: float) -> (float, str):
        """Calculate BMI and category."""
        bmi = round(weight / ((height / 100) ** 2), 2)
        if bmi < 18.5:
            cat = "underweight"
        elif 18.5 <= bmi < 25:
            cat = "normal"
        elif 25 <= bmi < 30:
            cat = "overweight"
        else:
            cat = "obese"
        return bmi, cat

    # --------------------------
    # Dosha analysis (authentic weighted scoring)
    # --------------------------
    def analyze_dosha(self, patient: dict) -> dict:
        vata, pitta, kapha = 0, 0, 0

        # BMI and body frame
        bmi = patient.get("bmi", 22)
        frame = str(patient.get("body_frame", "")).lower()
        if bmi < 18.5 or "thin" in frame:
            vata += 5
        elif 18.5 <= bmi < 25 or "medium" in frame:
            pitta += 4; kapha += 1
        elif bmi >= 25 or "heavy" in frame:
            kapha += 5

        # Digestion / Agni
        agni = str(patient.get("agni", "sama")).lower()
        digestion = str(patient.get("digestion", "")).lower()
        if agni == "manda" or "heavy" in digestion or "slow" in digestion:
            kapha += 4
        elif agni == "tikshna" or "acidity" in digestion:
            pitta += 4
        elif agni == "vishama" or "irregular" in digestion:
            vata += 4
        else:
            vata += 1; pitta += 1; kapha += 1

        # Appetite
        appetite = str(patient.get("appetite", "")).lower()
        if "low" in appetite:
            kapha += 2
        if "variable" in appetite:
            vata += 2
        if "high" in appetite:
            pitta += 2

        # Sleep
        sleep = str(patient.get("sleep_quality", "")).lower()
        if "light" in sleep or "insomnia" in sleep:
            vata += 3
        if "disturbed" in sleep:
            pitta += 2
        if "deep" in sleep or "excessive" in sleep:
            kapha += 3

        # Emotions
        emo = str(patient.get("emotional_tendencies", "")).lower()
        if "anxious" in emo or "restless" in emo:
            vata += 3
        if "irritable" in emo or "angry" in emo:
            pitta += 3
        if "calm" in emo or "lethargic" in emo:
            kapha += 3

        # Stress
        stress = str(patient.get("stress_levels", "medium")).lower()
        if stress == "high":
            vata += 2; pitta += 2
        elif stress == "medium":
            vata += 1; pitta += 1
        else:
            kapha += 1

        # Season & climate
        season = str(patient.get("season", "spring")).lower()
        climate = str(patient.get("climate", "temperate")).lower()
        if season in ["autumn", "fall"]:
            vata += 1
        elif season == "summer":
            pitta += 1
        elif season in ["winter", "spring"]:
            kapha += 1

        if "dry" in climate or "cold" in climate:
            vata += 1
        if "hot" in climate:
            pitta += 1
        if "humid" in climate:
            kapha += 1

        # Normalize to %
        total = vata + pitta + kapha
        if total == 0:
            return {"vata": 33.3, "pitta": 33.3, "kapha": 33.4}

        percentages = {
            "vata": round(vata / total * 100, 1),
            "pitta": round(pitta / total * 100, 1),
            "kapha": round(kapha / total * 100, 1)
        }
        dominant = max(percentages, key=percentages.get)
        dom_pct = percentages[dominant]

        severity = "balanced"
        if dom_pct >= 60: severity = "high"
        elif dom_pct >= 45: severity = "moderate"
        else: severity = "mild"

        return {
            "percentages": percentages,
            "dominant_dosha": dominant,
            "imbalance_severity": severity
        }

    # --------------------------
    # Macronutrients
    # --------------------------
    def calculate_macros(self, calories: float, dosha: dict, goals: str, patient: dict) -> dict:
        # Base ratios
        if "loss" in goals.lower():
            p, c, f = 0.3, 0.35, 0.35
        elif "gain" in goals.lower():
            p, c, f = 0.25, 0.5, 0.25
        else:
            p, c, f = 0.2, 0.55, 0.25

        # Dosha adjustments
        dominant = dosha["dominant_dosha"]
        if dominant == "vata":
            f += 0.05; c -= 0.05
        elif dominant == "pitta":
            c += 0.05; p -= 0.05
        elif dominant == "kapha":
            p += 0.05; f -= 0.05

        # Normalize
        total = p + c + f
        p, c, f = p/total, c/total, f/total

        return {
            "protein_grams": round((calories * p) / 4, 1),
            "carbs_grams": round((calories * c) / 4, 1),
            "fat_grams": round((calories * f) / 9, 1),
            "protein_percentage": round(p * 100, 1),
            "carbs_percentage": round(c * 100, 1),
            "fat_percentage": round(f * 100, 1),
            "fiber_grams": round(patient.get("weight", 60) * 0.4, 1)
        }

    # --------------------------
    # Micronutrients
    # --------------------------
    def calculate_micros(self, patient: dict) -> dict:
        age = patient.get("age", 30)
        gender = str(patient.get("gender", "female")).lower()
        conditions = [c.lower() for c in patient.get("medical_conditions", [])]

        micros = {
            "vitamin_d_iu": 600 if age < 70 else 800,
            "vitamin_b12_mcg": 2.4,
            "iron_mg": 18 if gender == "female" and age < 51 else 8,
            "calcium_mg": 1000 if age < 51 else 1200,
            "magnesium_mg": 310 if gender == "female" else 400,
            "zinc_mg": 8 if gender == "female" else 11,
            "folate_mcg": 400,
            "vitamin_c_mg": 75 if gender == "female" else 90,
            "omega3_g": 1.1 if gender == "female" else 1.6,
            "selenium_mcg": 55,
            "iodine_mcg": 150
        }

        if "hypothyroid" in conditions:
            micros["iodine_mcg"] *= 1.2
            micros["selenium_mcg"] *= 1.3
            micros["zinc_mg"] *= 1.2
        if "vitamin d deficiency" in conditions:
            micros["vitamin_d_iu"] *= 2

        return {k: round(v, 2) for k, v in micros.items()}

    # --------------------------
    # Hydration
    # --------------------------
    def calculate_hydration(self, patient: dict, calories: float) -> dict:
        weight = patient.get("weight", 60)
        activity = str(patient.get("activity_level", "moderate")).lower()
        climate = str(patient.get("climate", "temperate")).lower()

        base = weight * 35
        act_mult = {"sedentary": 1.0, "light": 1.1, "moderate": 1.2, "active": 1.3, "very active": 1.4}
        water = base * act_mult.get(activity, 1.2)

        if "hot" in climate:
            water *= 1.2
        elif "cold" in climate:
            water *= 0.9

        metabolic = calories * 0.5

        return {
            "total_water_liters": round((water + metabolic) / 1000, 2),
            "base_water_liters": round(base / 1000, 2),
            "activity_adjustment_liters": round((water - base) / 1000, 2),
            "metabolic_water_ml": round(metabolic, 1)
        }

    # --------------------------
    # Risks
    # --------------------------
    def assess_risks(self, patient: dict, bmi: float, dosha: dict) -> dict:
        risks = {"metabolic_risk": "low", "cardiovascular_risk": "low",
                 "digestive_risk": "low", "hormonal_risk": "low",
                 "inflammatory_risk": "low", "risk_factors": []}

        conds = [c.lower() for c in patient.get("medical_conditions", [])]

        if bmi >= 30:
            risks["metabolic_risk"] = "high"; risks["risk_factors"].append("Obesity")
        elif bmi >= 25:
            risks["metabolic_risk"] = "medium"; risks["risk_factors"].append("Overweight")
        elif bmi < 18.5:
            risks["metabolic_risk"] = "medium"; risks["risk_factors"].append("Underweight")

        if "hypertension" in conds:
            risks["cardiovascular_risk"] = "high"
        if "ibs" in conds or "constipation" in conds:
            risks["digestive_risk"] = "medium"
        if "hypothyroid" in conds:
            risks["hormonal_risk"] = "medium"; risks["risk_factors"].append("Hypothyroidism")

        dominant = dosha["dominant_dosha"]
        if dosha["percentages"][dominant] > 60:
            if dominant == "vata":
                risks["digestive_risk"] = "high"; risks["risk_factors"].append("Severe Vata imbalance")
            if dominant == "pitta":
                risks["inflammatory_risk"] = "high"; risks["risk_factors"].append("Severe Pitta imbalance")
            if dominant == "kapha":
                risks["metabolic_risk"] = "high"; risks["risk_factors"].append("Severe Kapha imbalance")

        return risks

    # --------------------------
    # Main analysis
    # --------------------------
    def analyze(self, patient: dict) -> dict:
        pid = patient.get("patient_id", "P001")
        age = patient.get("age", 30)
        gender = patient.get("gender", "female")
        weight = patient.get("weight", 60)
        height = patient.get("height", 165)
        activity = patient.get("activity_level", "moderate")
        goal = patient.get("goals", "maintenance")

        bmi, bmi_cat = self.compute_bmi(weight, height)
        bmr = self.calculate_bmr(weight, height, age, gender)
        tdee = self.calculate_tdee(bmr, activity)

        goal_mult = 0.85 if "loss" in goal.lower() else 1.15 if "gain" in goal.lower() else 1.0
        target_cal = round(tdee * goal_mult, 2)

        dosha = self.analyze_dosha({**patient, "bmi": bmi})
        macros = self.calculate_macros(target_cal, dosha, goal, patient)
        micros = self.calculate_micros(patient)
        hydration = self.calculate_hydration(patient, target_cal)
        risks = self.assess_risks(patient, bmi, dosha)

        # Final output (fixed schema, dynamic values)
        return {
            "patient_id": pid,
            "timestamp": datetime.now().isoformat(),
            "basic_info": {
                "age": age, "gender": gender, "weight": weight, "height": height,
                "bmi": bmi, "bmi_category": bmi_cat, "activity_level": activity, "goals": goal
            },
            "caloric_profile": {
                "bmr": round(bmr, 2), "tdee": round(tdee, 2),
                "target_daily_calories": target_cal,
                "weekly_calories": round(target_cal * 7, 2),
                "goal_adjustment_factor": goal_mult
            },
            "dosha_constitution": dosha,
            "macronutrient_targets": macros,
            "micronutrient_targets": micros,
            "hydration_requirements": hydration,
            "health_risk_assessment": risks,
            "dietary_constraints": {
                "diet_type": patient.get("diet_type"),
                "allergies": patient.get("allergies", []),
                "food_intolerances": patient.get("food_intolerances", []),
                "medical_conditions": patient.get("medical_conditions", []),
                "cuisine_preferences": patient.get("cuisine_preferences", []),
                "favorite_foods": patient.get("favorite_foods", []),
                "disliked_foods": patient.get("disliked_foods", [])
            },
            "lifestyle_factors": {
                "stress_level": patient.get("stress_levels"),
                "sleep_quality": patient.get("sleep_quality"),
                "digestion_status": patient.get("digestion"),
                "appetite_pattern": patient.get("appetite"),
                "workout_type": patient.get("workout_type"),
                "workout_frequency": patient.get("workout_frequency"),
                "season": patient.get("season"),
                "climate": patient.get("climate")
            },
            "analysis_metadata": {
                "analysis_version": "2.0-dynamic",
                "source_file": "patient_data.json",
                "parameters_used": list(patient.keys())
            }
        }


def analyze_patient(patient_dict: dict) -> dict:
    return AyurvedicDietAnalyzer().analyze(patient_dict)


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.abspath(os.path.join(base_dir, "../data"))
    input_path = os.path.join(data_dir, "patient_data.json")
    out_path = os.path.join(data_dir, "P001.json")

    if os.path.exists(input_path):
        with open(input_path) as f:
            patient = json.load(f)
        result = analyze_patient(patient)
        os.makedirs(data_dir, exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Analysis complete -> {out_path}")
    else:
        print("No patient_data.json found")
