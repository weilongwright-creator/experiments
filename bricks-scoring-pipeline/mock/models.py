import pandas as pd


class HousingRiskModel:
    """Scores risk based on housing stability and income."""
    model_id = "housing_risk"

    _housing_weights = {"owned": 0.1, "rented": 0.3, "unstable": 0.7, "unhoused": 0.95}
    _income_weights = {"high": 0.0, "medium": 0.2, "low": 0.5}

    def predict(self, df: pd.DataFrame) -> pd.Series:
        housing = df["housing_status"].map(self._housing_weights).fillna(0.5)
        income = df["income_level"].map(self._income_weights).fillna(0.3)
        return (housing * 0.6 + income * 0.4).clip(0, 1).rename("housing_risk")


class EconomicRiskModel:
    """Scores risk based on employment and income."""
    model_id = "economic_risk"

    _employment_weights = {
        "employed": 0.1, "part_time": 0.4, "unemployed": 0.8, "disabled": 0.6
    }
    _income_weights = {"high": 0.0, "medium": 0.25, "low": 0.6}

    def predict(self, df: pd.DataFrame) -> pd.Series:
        employment = df["employment_status"].map(self._employment_weights).fillna(0.5)
        income = df["income_level"].map(self._income_weights).fillna(0.3)
        return (employment * 0.5 + income * 0.5).clip(0, 1).rename("economic_risk")


class HealthAccessRiskModel:
    """Scores risk based on healthcare access and age."""
    model_id = "health_access_risk"

    def predict(self, df: pd.DataFrame) -> pd.Series:
        access = 1 - (df["healthcare_access_score"] / 10)
        age_factor = (df["age"].clip(18, 85) - 18) / 67 * 0.3
        return (access * 0.7 + age_factor).clip(0, 1).rename("health_access_risk")


ALL_MODELS = [HousingRiskModel(), EconomicRiskModel(), HealthAccessRiskModel()]
