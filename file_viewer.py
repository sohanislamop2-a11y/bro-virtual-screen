import sys, tkinter as tk
path = sys.argv[1]
root = tk.Tk()
root.title(f"File Viewer - {path.split('/')[-1]}")
root.geometry("640x480+320+160")
text = tk.Text(root, font=("DejaVu Sans", 13))
text.pack(fill="both", expand=True)
try:
    text.insert("1.0", open(path, errors="replace").read()[:8000])
except Exception as e:
    text.insert("1.0", f"porte parlam na: {e}")
root.mainloop()
