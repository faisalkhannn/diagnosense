import pandas as pd
import numpy as np
import os
import pickle
import warnings
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, mean_squared_error, classification_report

warnings.filterwarnings('ignore')

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
os.makedirs(ARTIFACT_DIR, exist_ok=True)

data = pd.read_csv(os.path.join(DATA_DIR, "Training.csv"))
print("Original shape:", data.shape)
print("Null values:", data.isnull().sum().sum())
print("Duplicated rows:", data.duplicated().sum())

data1 = data.drop_duplicates(subset=data.columns[:-1])
print("After dedup shape:", data1.shape)

x = data1.iloc[:, :-1].copy()
y = data1[["prognosis"]]

le = LabelEncoder()
le.fit(y)
y = le.transform(y)

def data_aug(x, y, times=3):
    x_aug = [x]
    y_aug = [pd.Series(y)]
    for i in range(times):
        for j in range(len(x)):
            x_new = x.copy()
            num_flips = 3
            cols = np.random.choice(x.shape[1], num_flips)
            for col in cols:
                x_new.iloc[j, col] = 1 - x_new.iloc[j, col]
        x_aug.append(x_new)
        y_aug.append(pd.Series(y))
    x_aug = pd.concat(x_aug, axis=0)
    y_aug = pd.concat(y_aug, axis=0)
    return x_aug, y_aug

x_aug, y_aug = data_aug(x, y, times=3)
print(f"Augmented: x={len(x_aug)}, y={len(y_aug)}")

x_train, x_test, y_train, y_test = train_test_split(
    x_aug, y_aug, test_size=0.3, random_state=42
)

# ── KNN ──
print("\n===== KNN =====")
knn = KNeighborsClassifier(n_neighbors=45)
knn.fit(x_train, y_train)
print("Train Accuracy:", accuracy_score(y_train, knn.predict(x_train)))
print("Test Accuracy:", accuracy_score(y_test, knn.predict(x_test)))
print("Train RMSE:", np.sqrt(mean_squared_error(y_train, knn.predict(x_train))))
print("Test RMSE:", np.sqrt(mean_squared_error(y_test, knn.predict(x_test))))

# ── MNB ──
print("\n===== Multinomial Naive Bayes =====")
mnb = MultinomialNB()
mnb.fit(x_train, y_train)
print("Train Accuracy:", accuracy_score(y_train, mnb.predict(x_train)))
print("Test Accuracy:", accuracy_score(y_test, mnb.predict(x_test)))
print("Train RMSE:", np.sqrt(mean_squared_error(y_train, mnb.predict(x_train))))
print("Test RMSE:", np.sqrt(mean_squared_error(y_test, mnb.predict(x_test))))
print(classification_report(y_test, mnb.predict(x_test)))

# ── RF ──
print("\n===== Random Forest =====")
rfc = RandomForestClassifier(n_estimators=80, max_depth=7, random_state=42)
rfc.fit(x_train, y_train)
print("Train Accuracy:", accuracy_score(y_train, rfc.predict(x_train)))
print("Test Accuracy:", accuracy_score(y_test, rfc.predict(x_test)))
print("Train RMSE:", np.sqrt(mean_squared_error(y_train, rfc.predict(x_train))))
print("Test RMSE:", np.sqrt(mean_squared_error(y_test, rfc.predict(x_test))))

# ── SAVE ──
disease_dict = dict(enumerate(le.classes_))
symptoms_list = list(x.columns)

# Save all three models for comparison page
pickle.dump(mnb, open(os.path.join(ARTIFACT_DIR, "model.pkl"), "wb"))
pickle.dump(knn, open(os.path.join(ARTIFACT_DIR, "knn_model.pkl"), "wb"))
pickle.dump(rfc, open(os.path.join(ARTIFACT_DIR, "rf_model.pkl"), "wb"))
pickle.dump(le, open(os.path.join(ARTIFACT_DIR, "label_encoder.pkl"), "wb"))
pickle.dump(symptoms_list, open(os.path.join(ARTIFACT_DIR, "symptoms_list.pkl"), "wb"))
pickle.dump(disease_dict, open(os.path.join(ARTIFACT_DIR, "disease_dict.pkl"), "wb"))

# Save accuracy scores for the comparison page
model_scores = {
    "knn": {
        "train_acc": round(accuracy_score(y_train, knn.predict(x_train)) * 100, 2),
        "test_acc": round(accuracy_score(y_test, knn.predict(x_test)) * 100, 2),
        "train_rmse": round(np.sqrt(mean_squared_error(y_train, knn.predict(x_train))), 4),
        "test_rmse": round(np.sqrt(mean_squared_error(y_test, knn.predict(x_test))), 4),
    },
    "mnb": {
        "train_acc": round(accuracy_score(y_train, mnb.predict(x_train)) * 100, 2),
        "test_acc": round(accuracy_score(y_test, mnb.predict(x_test)) * 100, 2),
        "train_rmse": round(np.sqrt(mean_squared_error(y_train, mnb.predict(x_train))), 4),
        "test_rmse": round(np.sqrt(mean_squared_error(y_test, mnb.predict(x_test))), 4),
    },
    "rf": {
        "train_acc": round(accuracy_score(y_train, rfc.predict(x_train)) * 100, 2),
        "test_acc": round(accuracy_score(y_test, rfc.predict(x_test)) * 100, 2),
        "train_rmse": round(np.sqrt(mean_squared_error(y_train, rfc.predict(x_train))), 4),
        "test_rmse": round(np.sqrt(mean_squared_error(y_test, rfc.predict(x_test))), 4),
    },
}
pickle.dump(model_scores, open(os.path.join(ARTIFACT_DIR, "model_scores.pkl"), "wb"))

print("\n✅ All artifacts saved to /artifacts/")
print(f"   • model.pkl, knn_model.pkl, rf_model.pkl")
print(f"   • label_encoder.pkl")
print(f"   • symptoms_list.pkl  ({len(symptoms_list)} symptoms)")
print(f"   • disease_dict.pkl   ({len(disease_dict)} diseases)")
print(f"   • model_scores.pkl")