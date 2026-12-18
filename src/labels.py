import hashlib
import pandas as pd
from sklearn.model_selection import train_test_split

def clean_tdw(df):
    """Entfernt Sätze mit widersprüchlichen Labels komplett, reduziert die übrigen
    exakten Duplikate auf eine Zeile und hängt sentence_id an (sha1, 12 Zeichen)."""

    mask = df["sentence"].duplicated(keep=False)
    labels_per_sentence = df[mask].groupby("sentence")["label"].nunique()
    conflicting = labels_per_sentence[labels_per_sentence > 1]
    
    conf = conflicting.index
    
    df_clean = df[~df["sentence"].isin(conf)]
    df_clean = df_clean.drop_duplicates(subset="sentence", keep="first").reset_index(drop=True)

    sentence_id = []

    for sentence in df_clean["sentence"]:
        s_id = hashlib.sha1(sentence.encode("utf-8")).hexdigest()[:12]
        sentence_id.append(s_id)

    df_clean["sentence_id"] = sentence_id

    return df_clean

def split_tdw(df_clean, test_size=0.2, seed=42):
    """Geschichteter Zufallssplit nach label. Gibt eine Tabelle sentence_id | split zurück."""

    train_set, test_set = train_test_split(df_clean, test_size=test_size, stratify = df_clean["label"], random_state=seed)

    train_part = train_set[["sentence_id"]].copy()
    train_part["split"] = "train"
    test_part = test_set[["sentence_id"]].copy()
    test_part["split"] = "test"

    split_table = pd.concat([train_part, test_part]).sort_values("sentence_id").reset_index(drop=True)

    return split_table
