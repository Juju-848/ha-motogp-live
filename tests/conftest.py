import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


def pytest_configure(config):
    # Importer tôt le custom_components du dépôt, avant que le plugin de test
    # n'ajoute son propre dossier de configuration au chemin d'import.
    import custom_components  # noqa: F401


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield
