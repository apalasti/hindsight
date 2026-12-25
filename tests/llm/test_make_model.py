from hindsight.llm import LlmSettings, make_model


def test_model_name_follows_settings() -> None:
    model = make_model(LlmSettings(model="some-model", base_url="http://x/v1"), "k")
    assert model.model_name == "some-model"
