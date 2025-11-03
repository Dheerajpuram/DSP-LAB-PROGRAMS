import tkinter as tk
from tkinter import scrolledtext, messagebox
from tkinter import ttk
import zlib
import base64
import binascii
import codecs
import urllib.parse
import ast
import random
import string

# ---------- Functions for obfuscation ----------
def rename_variables_and_functions(code_str: str) -> str:
    """Rename all variables and function names randomly in the code."""
    class RenameTransformer(ast.NodeTransformer):
        def __init__(self):
            super().__init__()
            self.name_map = {}

        def random_name(self):
            return ''.join(random.choices(string.ascii_letters, k=8))

        def get_new_name(self, old_name):
            if old_name not in self.name_map:
                self.name_map[old_name] = self.random_name()
            return self.name_map[old_name]

        def visit_FunctionDef(self, node):
            node.name = self.get_new_name(node.name)
            node.args = self.visit(node.args)
            node.body = [self.visit(n) for n in node.body]
            return node

        def visit_arg(self, node):
            node.arg = self.get_new_name(node.arg)
            return node

        def visit_Name(self, node):
            if isinstance(node.ctx, (ast.Store, ast.Load, ast.Del)):
                node.id = self.get_new_name(node.id)
            return node

        def visit_ClassDef(self, node):
            node.name = self.get_new_name(node.name)
            node.body = [self.visit(n) for n in node.body]
            return node

    try:
        tree = ast.parse(code_str)
        transformer = RenameTransformer()
        tree = transformer.visit(tree)
        ast.fix_missing_locations(tree)
        renamed_code = ast.unparse(tree)
        return renamed_code
    except Exception as e:
        raise ValueError(f"Failed to rename variables/functions: {e}")

def obfuscate_function(code_str: str, technique: str = "Compressed + Base64") -> str:
    """Obfuscate a Python function by compressing and encoding its source."""
    src = code_str.strip()
    if technique == "Base64 only":
        b64 = base64.b64encode(src.encode('utf-8')).decode('ascii')
        return "OBFv0:" + b64
    elif technique == "Compressed + Base64":
        compressed = zlib.compress(src.encode('utf-8'))
        b64 = base64.b64encode(compressed).decode('ascii')
        return "OBFv1:" + b64
    elif technique == "Rename Variables / Functions":
        renamed_code = rename_variables_and_functions(src)
        b64 = base64.b64encode(renamed_code.encode('utf-8')).decode('ascii')
        return "OBFv_rename:" + b64
    else:
        raise ValueError("Unsupported obfuscation technique")

def load_obfuscated(blob: str):
    """Decode an obfuscated blob and return the function."""
    if blob.startswith("OBFv1:"):
        b64 = blob.split(":", 1)[1]
        compressed = base64.b64decode(b64.encode('ascii'))
        src = zlib.decompress(compressed).decode('utf-8')
    elif blob.startswith("OBFv0:"):
        b64 = blob.split(":", 1)[1]
        src = base64.b64decode(b64.encode('ascii')).decode('utf-8')
    elif blob.startswith("OBFv_rename:"):
        b64 = blob.split(":", 1)[1]
        src = base64.b64decode(b64.encode('ascii')).decode('utf-8')
    else:
        raise ValueError("Unsupported blob format")
    ns = {}
    exec(src, ns)
    # Return the first function found
    for obj in ns.values():
        if callable(obj):
            return obj
    raise ValueError("No function found in decoded blob")

# ---------- GUI Setup ----------
def add_retrieve_section(root):
    """Add the retrieve section to the GUI."""
    frame = tk.Frame(root)
    frame.pack(fill='x', padx=10, pady=10)
    tk.Label(frame, text="Retrieve Function from Obfuscated Blob:", font=("Arial", 12, "bold")).pack(anchor="w", padx=10)

    retrieve_input = tk.Entry(frame, width=80)
    retrieve_input.pack(padx=10, pady=3)

    technique_var = tk.StringVar(value="Base64 only")
    technique_combo = ttk.Combobox(frame, textvariable=technique_var, state="readonly", width=30)
    technique_combo['values'] = (
        "Base64 only",
        "Hex Encode",
        "ROT13",
        "URL Percent Encode",
        "XOR Obfuscation",
        "Whitespace / Concat Obfuscation",
        "Compressed + Base64",
        "Rename Variables / Functions"
    )
    technique_combo.pack(padx=10, pady=3)

    xor_key_label = tk.Label(frame, text="XOR Key:", font=("Arial", 12))
    xor_key_entry = tk.Entry(frame, width=30)
    xor_key_label.pack(pady=5)
    xor_key_entry.pack()
    xor_key_label.config(state='disabled')
    xor_key_entry.config(state='disabled')

    def on_technique_change(event=None):
        if technique_var.get() == "XOR Obfuscation":
            xor_key_label.config(state='normal')
            xor_key_entry.config(state='normal')
        else:
            xor_key_label.config(state='disabled')
            xor_key_entry.config(state='disabled')

    technique_combo.bind("<<ComboboxSelected>>", on_technique_change)

    def retrieve_function_from_blob(blob: str, technique: str, xor_key: str = "") -> str:
        """Decode an obfuscated blob and return the source code of the function."""
        if technique == "Compressed + Base64":
            if not blob.startswith("OBFv1:"):
                raise ValueError("Blob does not match Compressed + Base64 format")
            b64 = blob.split(":", 1)[1]
            compressed = base64.b64decode(b64.encode('ascii'))
            src = zlib.decompress(compressed).decode('utf-8')
        elif technique == "Base64 only":
            if not blob.startswith("OBFv0:"):
                raise ValueError("Blob does not match Base64 only format")
            b64 = blob.split(":", 1)[1]
            src = base64.b64decode(b64.encode('ascii')).decode('utf-8')
        elif technique == "Hex Encode":
            if not blob.startswith("OBFv_hex:"):
                raise ValueError("Blob does not match Hex Encode format")
            hexstr = blob.split(":", 1)[1]
            src = binascii.unhexlify(hexstr.encode('ascii')).decode('utf-8')
        elif technique == "ROT13":
            if not blob.startswith("OBFv_rot13:"):
                raise ValueError("Blob does not match ROT13 format")
            rot13 = blob.split(":", 1)[1]
            src = codecs.decode(rot13, 'rot_13')
        elif technique == "URL Percent Encode":
            if not blob.startswith("OBFv_url:"):
                raise ValueError("Blob does not match URL Percent Encode format")
            urlenc = blob.split(":", 1)[1]
            src = urllib.parse.unquote(urlenc)
        elif technique == "XOR Obfuscation":
            if not blob.startswith("OBFv_xor:"):
                raise ValueError("Blob does not match XOR Obfuscation format")
            parts = blob.split(":", 2)
            if len(parts) != 3:
                raise ValueError("Malformed XOR blob")
            key = xor_key
            if not key:
                raise ValueError("XOR key is required for XOR Obfuscation")
            payload = parts[2]
            payload_bytes = base64.b64decode(payload.encode('ascii'))
            key_bytes = key.encode('utf-8')
            src_bytes = bytes([b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(payload_bytes)])
            src = src_bytes.decode('utf-8')
        elif technique == "Whitespace / Concat Obfuscation":
            if not blob.startswith("OBFv_ws:"):
                raise ValueError("Blob does not match Whitespace / Concat Obfuscation format")
            ws = blob.split(":", 1)[1]
            src = ws.replace("_obf_", "\n")
        elif technique == "Rename Variables / Functions":
            if not blob.startswith("OBFv_rename:"):
                raise ValueError("Blob does not match Rename Variables / Functions format")
            b64 = blob.split(":", 1)[1]
            src = base64.b64decode(b64.encode('ascii')).decode('utf-8')
        else:
            raise ValueError("Unsupported or unknown technique")
        return src

    retrieve_output = scrolledtext.ScrolledText(frame, height=8, width=80, state="disabled")
    retrieve_output.pack(padx=10, pady=3)

    def on_retrieve():
        blob = retrieve_input.get().strip()
        if not blob:
            messagebox.showwarning("Warning", "Please enter an obfuscated blob!")
            return
        selected_technique = technique_var.get()
        xor_key = xor_key_entry.get()
        try:
            src = retrieve_function_from_blob(blob, selected_technique, xor_key)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to retrieve function: {e}")
            return
        retrieve_output.config(state="normal")
        retrieve_output.delete("1.0", tk.END)
        retrieve_output.insert(tk.END, src)
        retrieve_output.config(state="disabled")

    # Place the button visibly at the bottom of the retrieve section
    tk.Button(frame, text="Run / Retrieve Original", command=on_retrieve, font=("Arial", 12)).pack(pady=10, fill='x')


def create_gui():
    root = tk.Tk()
    root.title("Python Function Obfuscator & Executor")
    root.geometry("750x600")

    # Make the main window scrollable
    main_canvas = tk.Canvas(root)
    main_scrollbar = tk.Scrollbar(root, orient="vertical", command=main_canvas.yview)
    main_canvas.configure(yscrollcommand=main_scrollbar.set)

    main_scrollbar.pack(side="right", fill="y")
    main_canvas.pack(side="left", fill="both", expand=True)

    main_frame = tk.Frame(main_canvas)
    main_canvas.create_window((0, 0), window=main_frame, anchor="nw")

    def on_frame_configure(event):
        main_canvas.configure(scrollregion=main_canvas.bbox("all"))

    main_frame.bind("<Configure>", on_frame_configure)

    # Input function label and textbox
    tk.Label(main_frame, text="Enter Python Function:", font=("Arial", 12)).pack(pady=5)
    input_box = scrolledtext.ScrolledText(main_frame, height=10, width=80)
    input_box.pack()

    # Obfuscation technique selection
    tk.Label(main_frame, text="Select Obfuscation Technique:", font=("Arial", 12)).pack(pady=5)
    technique_var = tk.StringVar(value="Base64 only")
    technique_combo = ttk.Combobox(main_frame, textvariable=technique_var, state="readonly", width=30)
    technique_combo['values'] = (
        "Base64 only",
        "Hex Encode",
        "ROT13",
        "URL Percent Encode",
        "XOR Obfuscation",
        "Whitespace / Concat Obfuscation",
        "Compressed + Base64",
        "Rename Variables / Functions"
    )
    technique_combo.pack()

    # XOR key label and entry (only enabled for XOR)
    xor_key_label = tk.Label(main_frame, text="XOR Key:", font=("Arial", 12))
    xor_key_entry = tk.Entry(main_frame, width=30)
    xor_key_label.pack(pady=5)
    xor_key_entry.pack()
    xor_key_label.config(state='disabled')
    xor_key_entry.config(state='disabled')

    def on_technique_change(event=None):
        if technique_var.get() == "XOR Obfuscation":
            xor_key_label.config(state='normal')
            xor_key_entry.config(state='normal')
        else:
            xor_key_label.config(state='disabled')
            xor_key_entry.config(state='disabled')

    technique_combo.bind("<<ComboboxSelected>>", on_technique_change)

    # Obfuscate button
    def on_obfuscate():
        code_str = input_box.get("1.0", tk.END).strip()
        if not code_str:
            messagebox.showwarning("Warning", "Please enter a Python function!")
            return

        temp_ns = {}
        try:
            exec(code_str, temp_ns)
        except Exception as e:
            messagebox.showerror("Error", f"Invalid Python function: {e}")
            return

        func = None
        for obj in temp_ns.values():
            if callable(obj):
                func = obj
                break

        if not func:
            messagebox.showerror("Error", "No valid function found in input!")
            return

        global current_blob
        selected_technique = technique_var.get()
        try:
            current_blob = obfuscate_function(code_str, selected_technique)
        except Exception as e:
            messagebox.showerror("Error", f"Obfuscation failed: {e}")
            return
        output_box.config(state="normal")
        output_box.delete("1.0", tk.END)
        output_box.insert(tk.END, current_blob)
        output_box.config(state="disabled")
        messagebox.showinfo("Success", "Function obfuscated successfully!")

    tk.Button(main_frame, text="Obfuscate Function", command=on_obfuscate, font=("Arial", 12)).pack(pady=10)

    # Output label and textbox
    tk.Label(main_frame, text="Obfuscated Output:", font=("Arial", 12)).pack(pady=5)
    output_box = scrolledtext.ScrolledText(main_frame, height=8, width=80, state="disabled")
    output_box.pack()

    # Inputs for function execution
    tk.Label(main_frame, text="Function Inputs (comma separated):", font=("Arial", 12)).pack(pady=5)
    input_values_entry = tk.Entry(main_frame, width=50)
    input_values_entry.pack(pady=5)

    # Run button
    def on_run():
        if not current_blob:
            messagebox.showwarning("Warning", "No obfuscated function to run!")
            return
        try:
            func = load_obfuscated(current_blob)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load function: {e}")
            return

        input_str = input_values_entry.get().strip()
        if input_str:
            args = [eval(x) for x in input_str.split(",")]
        else:
            args = []

        try:
            result = func(*args)
            result_box.config(state="normal")
            result_box.delete("1.0", tk.END)
            result_box.insert(tk.END, str(result))
            result_box.config(state="disabled")
        except Exception as e:
            messagebox.showerror("Error", f"Function execution failed: {e}")

    tk.Button(main_frame, text="Run Obfuscated Function", command=on_run, font=("Arial", 12)).pack(pady=10)

    # Result label and textbox
    tk.Label(main_frame, text="Function Output:", font=("Arial", 12)).pack(pady=5)
    result_box = scrolledtext.ScrolledText(main_frame, height=5, width=50, state="disabled")
    result_box.pack()

    # Variable to hold current obfuscated blob
    global current_blob
    current_blob = ""
    # Add retrieve section below the execution/output section
    add_retrieve_section(main_frame)
    root.mainloop()

# ---------- Run GUI ----------
if __name__ == "__main__":
    create_gui()