import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import pandas as pd
import re
import os
import requests
from io import StringIO

# ------------------- PII Patterns -------------------
PII_PATTERNS = {
    "Email": r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+',
    "Phone": r'\b\d{10}\b',
    "Aadhaar": r'\b\d{4}\s?\d{4}\s?\d{4}\b',
    "PAN": r'[A-Z]{5}\d{4}[A-Z]{1}',
    "Name": r'\b[A-Z][a-z]+ [A-Z][a-z]+\b'
}

class PIIDetectorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PII Data Classification Tool")
        self.root.geometry("950x600")
        self.root.configure(bg="#1e1e2f")

        # ---------------- Header Banner ----------------
        header = tk.Frame(root, bg="#3b82f6", height=70)
        header.pack(fill="x")
        tk.Label(header, text="Intelligent PII Data Classification Tool",
                 font=("Helvetica", 22, "bold"), bg="#3b82f6", fg="white").pack(pady=15)

        # ---------------- Main Frame ----------------
        main_frame = tk.Frame(root, bg="#252541")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # URL Entry
        self.url_entry = tk.Entry(main_frame, font=("Arial", 12), width=50, relief="flat", bd=3)
        self.url_entry.pack(pady=10)
        self.url_entry.insert(0, "Enter dataset URL (optional)")

        # ---------------- Container Frame ----------------
        container_frame = tk.Frame(main_frame, bg="#1e293b", bd=0, highlightbackground="#6366f1", highlightthickness=2)
        container_frame.pack(fill="both", expand=True, padx=6, pady=6)

        # ---------------- Button Frame ----------------
        button_frame = tk.Frame(container_frame, bg="#1e293b")
        button_frame.pack(pady=10)

        # Modern ttk Button Styles
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Modern.TButton",
                        font=("Arial", 12, "bold"),
                        padding=8,
                        foreground="#fff",
                        background="#3b82f6",
                        borderwidth=0,
                        focusthickness=3,
                        focuscolor="#6366f1",
                        relief="flat")
        style.map("Modern.TButton",
                  background=[("active", "#2563eb"), ("!active", "#3b82f6")],
                  foreground=[("active", "#fff")])

        ttk.Button(button_frame, text="Load from URL", style="Modern.TButton", command=self.load_from_url).grid(row=0, column=0, padx=10)
        ttk.Button(button_frame, text="Upload Local File (CSV/TXT)", style="Modern.TButton", command=self.upload_file).grid(row=0, column=1, padx=10)

        # ---------------- Results Label ----------------
        tk.Label(container_frame, text="Detection Results",
                 font=("Helvetica", 14, "bold"), bg="#1e293b", fg="#facc15").pack(pady=10)

        # ---------------- Text Area ----------------
        text_area_frame = tk.Frame(container_frame, bg="#1e293b")
        text_area_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.text_area = tk.Text(text_area_frame, wrap="word", font=("Consolas", 11), height=20,
                                 bg="#111827", fg="#e5e7eb", insertbackground="white", relief="flat", bd=0)
        self.text_area.pack(fill='both', expand=True)

    # ------------------- Detect from URL (In Transit) -------------------
    def load_from_url(self):
        url = self.url_entry.get().strip()
        if not url.startswith("http"):
            messagebox.showerror("Invalid URL", "Please enter a valid URL (starting with http/https).")
            return
        try:
            response = requests.get(url)
            response.raise_for_status()
            if url.endswith(".csv"):
                df = pd.read_csv(StringIO(response.text), nrows=100)
                self.analyze_structured_data(df, "In Transit")
            else:
                text = response.text
                self.analyze_unstructured_data(text, "In Transit")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to fetch data: {e}")

    # ------------------- Detect from Local File (At Rest) -------------------
    def upload_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("CSV files","*.csv"),("Text files","*.txt")])
        if not file_path:
            return
        
        ext = os.path.splitext(file_path)[1].lower()
        try:
            if ext == ".csv":
                data = pd.read_csv(file_path, nrows=100)
                self.analyze_structured_data(data, "At Rest")
            elif ext == ".txt":
                with open(file_path, "r", encoding="utf-8") as f:
                    text = f.read()
                self.analyze_unstructured_data(text, "At Rest")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read file: {e}")

    # ------------------- Structured Data Analysis -------------------
    def analyze_structured_data(self, df, state):
        result = ["Data Type: Structured"]
        result.append(f"Data State: {state}")
        result.append("Data is currently being processed → In Use")

        pii_found = False
        for col in df.columns:
            col_data = df[col].astype(str).str.cat(sep=' ')
            for key, pattern in PII_PATTERNS.items():
                if re.search(pattern, col_data):
                    result.append(f"PII Detected: {key} found in column '{col}'")
                    pii_found = True
        
        if not pii_found:
            result.append("No PII Detected in structured dataset.")
        
        self.display_result(result)

    # ------------------- Unstructured Data Analysis -------------------
    def analyze_unstructured_data(self, text, state):
        result = ["Data Type: Unstructured"]
        result.append(f"Data State: {state}")
        result.append("Data is currently being processed → In Use")

        pii_found = False
        for key, pattern in PII_PATTERNS.items():
            matches = re.findall(pattern, text)
            if matches:
                result.append(f"PII Detected: {key} ({len(matches)} instances)")
                pii_found = True
        
        if not pii_found:
            result.append("No PII Detected in unstructured data.")
        
        self.display_result(result)

    def display_result(self, lines):
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(tk.END, "\n".join(lines))


if __name__ == "__main__":
    root = tk.Tk()
    app = PIIDetectorApp(root)
    root.mainloop()