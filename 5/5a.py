import tkinter as tk
from tkinter import messagebox
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

# --------------------------
# Load dataset
dataset_file = "/Users/dheeraj/Downloads/finalDSP/p5/phishing_dataset.csv"
df = pd.read_csv(dataset_file, encoding='ISO-8859-1', on_bad_lines='skip')

# Ensure no missing values in URL column
df['URL'] = df['URL'].fillna('')

# Labels are already numeric: 0 (legitimate), 1 (phishing)
y = df['Label']

# --------------------------
# Feature extraction function
def extract_features(url):
    features = []
    features.append(len(url))                     # URL length
    features.append(1 if '@' in url else 0)       # '@' symbol
    features.append(1 if url.startswith('https') else 0)  # 'https'
    features.append(url.count('-'))               # number of '-'
    features.append(url.count('.'))               # number of '.'
    suspicious_words = ['login', 'verify', 'secure', 'update', 'account']
    features.append(1 if any(word in url.lower() for word in suspicious_words) else 0)
    return features

# Apply feature extraction
X = df['URL'].astype(str).apply(extract_features).tolist()

# --------------------------
# Train/Test Split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# Train model
model = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
model.fit(X_train, y_train)

# Evaluate model
y_pred = model.predict(X_test)
print("✅ Model Accuracy (on test set):", accuracy_score(y_test, y_pred))

# --------------------------
# GUI Application
class PhishingDetectorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Phishing Website Detector")
        self.root.geometry("500x300")
        self.root.configure(bg="black")

        tk.Label(root, text="Enter URL to Check:", font=("Arial", 14, "bold"), bg="black", fg="white").pack(pady=10)
        self.url_entry = tk.Entry(root, width=55, font=("Arial", 12))
        self.url_entry.pack(pady=10)

        tk.Button(root, text="Check URL", font=("Arial", 12, "bold"),
                  bg="white", fg="black", command=self.check_url).pack(pady=15)

        self.result_label = tk.Label(root, text="", font=("Arial", 14, "bold"), bg="black")
        self.result_label.pack(pady=15)

    def check_url(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Input Error", "Please enter a URL.")
            return

        features = extract_features(url)
        prediction = model.predict([features])[0]

        if prediction == 1:
            self.result_label.config(text="⚠️ Phishing Website Detected!", fg="red")
        else:
            self.result_label.config(text="✅ Safe: Legitimate Website", fg="green")

# --------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = PhishingDetectorApp(root)
    root.mainloop()