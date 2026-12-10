from src.paths import DATA_DIR, INTERIM_DIR, PROJECT_ROOT, RAW_DIR


def test_project_root_is_repo_folder():
    requirements_file = PROJECT_ROOT / "requirements.txt"
    assert requirements_file.is_file()


def test_data_folders_are_nested_correctly():
    # raw und interim liegen nebeneinander direkt unter data/,
    # nicht ineinander (data/raw/interim wäre falsch)
    assert DATA_DIR.parent == PROJECT_ROOT
    assert RAW_DIR.parent == DATA_DIR
    assert INTERIM_DIR.parent == DATA_DIR
