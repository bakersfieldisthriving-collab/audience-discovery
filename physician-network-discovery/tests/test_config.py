from physician_network_discovery.config import load_app_config


def test_loads_state_clinic_categories_and_scoring_weights() -> None:
    config = load_app_config()

    assert "california med spa" in config.categories["california_med_spa"].seed_queries
    assert "texas TRT clinic" in config.categories["texas_trt_clinic"].seed_queries
    assert "tennessee longevity clinic" in config.categories["tennessee_longevity_clinic"].seed_queries
    assert config.scoring_weights["offers_glp1_services"] == 20
    assert sum(config.scoring_weights.values()) == 100
