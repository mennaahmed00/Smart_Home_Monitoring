"""Train and evaluate the supervised Decision Tree model."""

import sys
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "data" / "processed" / "readings.csv"
MODEL_OUTPUT = ROOT / "models" / "env_model_retrained.joblib"

FEATURES = [
    "temperature",
    "humidity",
    "motion",
    "light",
    "gas_raw",
    "hour",
]

REQUIRED_COLUMNS = FEATURES + ["label", "session_id"]


def main():
    if not DATASET.exists():
        sys.exit(f"Dataset not found: {DATASET}")

    df = pd.read_csv(DATASET)

    if df.empty:
        sys.exit(
            "Training stopped: dataset contains no confirmed readings. "
            "Collect and review genuine sensor sessions first."
        )

    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        sys.exit(f"Dataset missing columns: {sorted(missing)}")

    if df[REQUIRED_COLUMNS].isna().any().any():
        sys.exit("Dataset contains missing features, labels, or session IDs.")

    if not set(df["label"].unique()).issubset({0, 1}):
        sys.exit("Labels must be 0 (Normal) or 1 (Unusual).")

    if df["label"].nunique() != 2:
        sys.exit("Training stopped: both Normal and Unusual labels are required.")

    if df["session_id"].nunique() < 4:
        sys.exit(
            "Training stopped: at least four independent sessions are "
            "required for a session-separated train/test split."
        )

    X = df[FEATURES]
    y = df["label"].astype(int)
    groups = df["session_id"]

    splitter = GroupShuffleSplit(
        n_splits=20,
        test_size=0.25,
        random_state=42,
    )

    selected_split = None

    for train_indices, test_indices in splitter.split(X, y, groups):
        y_train = y.iloc[train_indices]
        y_test = y.iloc[test_indices]

        if y_train.nunique() == 2 and y_test.nunique() == 2:
            selected_split = (train_indices, test_indices)
            break

    if selected_split is None:
        sys.exit(
            "Training stopped: unable to create a session-separated split "
            "containing both classes in training and testing."
        )

    train_indices, test_indices = selected_split

    X_train = X.iloc[train_indices]
    X_test = X.iloc[test_indices]
    y_train = y.iloc[train_indices]
    y_test = y.iloc[test_indices]

    model = DecisionTreeClassifier(
        max_depth=5,
        class_weight="balanced",
        random_state=42,
    )

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    print("\nDecision Tree evaluation")
    print("Training rows:", len(X_train))
    print("Testing rows:", len(X_test))
    print("Training sessions:", groups.iloc[train_indices].nunique())
    print("Testing sessions:", groups.iloc[test_indices].nunique())

    print("\nClassification report:")
    print(
        classification_report(
            y_test,
            predictions,
            labels=[0, 1],
            target_names=["Normal", "Unusual"],
            zero_division=0,
        )
    )

    print("Confusion matrix:")
    print(confusion_matrix(y_test, predictions, labels=[0, 1]))

    # This is an evaluation report, not proof that the model is suitable
    # for safety-critical detection.
    if not MODEL_OUTPUT.parent.exists():
        MODEL_OUTPUT.parent.mkdir(parents=True)

    joblib.dump(
        {
            "model": model,
            "features": FEATURES,
            "sklearn": sklearn.__version__,
            "label_mapping": {0: "Normal", 1: "Unusual"},
        },
        MODEL_OUTPUT,
    )

    print("\nModel saved:", MODEL_OUTPUT)
    print("scikit-learn version:", sklearn.__version__)

if __name__ == "__main__":
    main()
