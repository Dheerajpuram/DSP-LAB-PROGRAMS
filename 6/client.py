import socket, ssl, threading
import base64, hashlib
from cryptography.fernet import Fernet
import tkinter as tk
from tkinter import scrolledtext, simpledialog, messagebox
from datetime import datetime

HOST = "127.0.0.1"
PORT = 12345

def derive_key(passphrase):
    return base64.urlsafe_b64encode(hashlib.sha256(passphrase.encode()).digest())

class ChatClient:
    def __init__(self, root):
        self.root = root
        self.root.title("Secure Chat Client")
        self.root.geometry("480x520")
        self.root.configure(bg="black")

        # --- Chat Display Area ---
        self.chat_area = scrolledtext.ScrolledText(
            root, state='disabled', wrap=tk.WORD,
            bg="black", fg="white", font=("Arial", 11)
        )
        self.chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        # --- Bottom Frame with Grid Layout ---
        bottom_frame = tk.Frame(root, bg="black")
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=10)

        # Text input box (white background)
        self.entry = tk.Text(bottom_frame, height=3, font=("Arial", 12), bg="white", fg="black", wrap=tk.WORD)
        self.entry.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # Send Button (black with white text)
        self.send_button = tk.Button(
            bottom_frame, text="Send",
            bg="black", fg="white",
            font=("Arial", 12, "bold"),
            width=10, command=self.send_message
        )
        self.send_button.grid(row=0, column=1, sticky="nsew")

        # Make the input box expand properly
        bottom_frame.grid_columnconfigure(0, weight=1)

        self.sock = None
        self.cipher = None
        self.name = None

        self.connect()

    def connect(self):
        self.name = simpledialog.askstring("Name", "Your display name:", parent=self.root)
        passphrase = simpledialog.askstring("Passphrase", "Shared passphrase (E2EE):", parent=self.root, show="*")

        if not self.name or not passphrase:
            messagebox.showerror("Error", "Name and passphrase are required!")
            self.root.destroy()
            return

        self.cipher = Fernet(derive_key(passphrase))

        context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

        try:
            sock = socket.create_connection((HOST, PORT))
            self.sock = context.wrap_socket(sock, server_hostname=HOST)
            self.display_message("[🔒] Connected via TLS. E2EE enabled.", "system")
            threading.Thread(target=self.receive_messages, daemon=True).start()
        except Exception as e:
            messagebox.showerror("Connection Failed", f"Could not connect: {e}")
            self.root.destroy()

    def display_message(self, message, sender="system"):
        self.chat_area.configure(state='normal')
        timestamp = datetime.now().strftime("%H:%M")

        if sender == "me":
            self.chat_area.insert(tk.END, f"Me [{timestamp}]: {message}\n")
        elif sender == "peer":
            self.chat_area.insert(tk.END, f"{message} [{timestamp}]\n")
        else:
            self.chat_area.insert(tk.END, message + "\n")

        self.chat_area.yview(tk.END)
        self.chat_area.configure(state='disabled')

    def receive_messages(self):
        while True:
            try:
                data = self.sock.recv(4096)
                if not data:
                    break
                msg = self.cipher.decrypt(data).decode()
                self.display_message(msg, "peer")
            except:
                break

    def send_message(self):
        msg = self.entry.get("1.0", tk.END).strip()
        if msg:
            full_msg = f"{self.name}: {msg}"
            encrypted = self.cipher.encrypt(full_msg.encode())
            try:
                self.sock.sendall(encrypted)
                self.display_message(full_msg, "me")
                self.entry.delete("1.0", tk.END)
            except:
                self.display_message("[❌] Failed to send message.", "system")
                self.sock.close()

if __name__ == "__main__":
    root = tk.Tk()
    ChatClient(root)
    root.mainloop()