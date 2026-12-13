import tkinter as tk
root = tk.Tk()
root.title("Bro Virtual Screen Test")
root.geometry("700x760+290+20")
label = tk.Label(root, text="Button-e click koro", font=("DejaVu Sans", 20))
label.pack(pady=12)
count = [0]
def on_click():
    count[0] += 1
    label.config(text=f"Click hoiche! Count: {count[0]}")
btn = tk.Button(root, text="CLICK ME", font=("DejaVu Sans", 18), command=on_click,
                bg="#2e7d32", fg="white", width=16, height=2)
btn.pack(pady=6)
entry = tk.Entry(root, font=("DejaVu Sans", 16), width=30)
entry.pack(pady=8)
entry.focus_set()
status = tk.Label(root, text="status: ready", font=("DejaVu Sans", 13), fg="#1565c0")
status.pack(pady=4)
canvas = tk.Canvas(root, width=620, height=300, bg="white", highlightthickness=2,
                   highlightbackground="#333333")
canvas.pack(pady=8)
canvas.create_text(310, 20, text="DRAW / DRAG / SCROLL AREA", font=("DejaVu Sans", 14))
box = canvas.create_rectangle(60, 60, 150, 130, fill="#ff9800", outline="black", width=2)
canvas.create_text(105, 95, text="DRAG ME", font=("DejaVu Sans", 12), tags="draglabel")
last = [None]
dragging_box = [False]
def set_status(t):
    status.config(text=f"status: {t}")
def on_press(e):
    last[0] = (e.x, e.y)
    x1, y1, x2, y2 = canvas.coords(box)
    dragging_box[0] = x1 <= e.x <= x2 and y1 <= e.y <= y2
    set_status(f"press {e.x},{e.y}" + (" box" if dragging_box[0] else ""))
def on_motion(e):
    if last[0] is None:
        return
    if dragging_box[0]:
        dx, dy = e.x - last[0][0], e.y - last[0][1]
        canvas.move(box, dx, dy); canvas.move("draglabel", dx, dy)
        set_status(f"box dragged to {int(canvas.coords(box)[0])},{int(canvas.coords(box)[1])}")
    else:
        canvas.create_line(last[0][0], last[0][1], e.x, e.y, fill="#c62828", width=3)
        set_status(f"drawing {e.x},{e.y}")
    last[0] = (e.x, e.y)
def on_release(e):
    set_status(f"release {e.x},{e.y}")
    last[0] = None; dragging_box[0] = False
canvas.bind("<ButtonPress-1>", on_press)
canvas.bind("<B1-Motion>", on_motion)
canvas.bind("<ButtonRelease-1>", on_release)
canvas.bind("<Double-Button-1>", lambda e: set_status("double click!"))
canvas.bind("<ButtonPress-3>", lambda e: set_status("right click!"))
canvas.bind("<ButtonPress-2>", lambda e: set_status("middle click!"))
def on_scroll(e):
    direction = "down" if e.num == 5 else "up" if e.num == 4 else \
        "right" if e.num == 7 else "left"
    set_status(f"scroll {direction}")
    canvas.move(box, 0, 12 if direction == "down" else -12 if direction == "up" else 0)
canvas.bind("<Button-4>", on_scroll); canvas.bind("<Button-5>", on_scroll)
# Tk button 6/7 (horizontal scroll) support kore na; X event pathano jay,
# kintu ei app-e status dekhabe na.
slider_val = tk.IntVar(value=20)
def on_slider(v):
    set_status(f"slider {int(float(v))}%")
slider = tk.Scale(root, from_=0, to=100, orient="horizontal", length=500,
                  variable=slider_val, command=on_slider, label="SLIDER",
                  font=("DejaVu Sans", 12))
slider.pack(pady=2)
menu = tk.Menu(root, tearoff=0)
menu.add_command(label="Menu Item One", command=lambda: set_status("menu one chosen"))
menu.add_command(label="Menu Item Two", command=lambda: set_status("menu two chosen"))
def on_right(e):
    set_status("right click menu open")
    menu.tk_popup(e.x_root, e.y_root)
canvas.bind("<ButtonPress-3>", on_right)
def fake_error():
    win = tk.Toplevel(root)
    win.title("Error")
    win.geometry("360x180+460+300")
    tk.Label(win, text="Error: kichu ekta vul hoiche!",
             font=("DejaVu Sans", 14)).pack(pady=25)
    tk.Button(win, text="OK", width=12,
              command=lambda: (set_status("error OK clicked"), win.destroy())).pack(side="left", padx=40)
    tk.Button(win, text="Cancel", width=12,
              command=lambda: (set_status("error Cancel clicked"), win.destroy())).pack(side="right", padx=40)
tk.Button(root, text="FAKE ERROR", font=("DejaVu Sans", 12), command=fake_error).pack(pady=2)
def fake_loading():
    set_status("Loading...")
    for i in range(1, 6):
        root.after(i * 700, lambda i=i: set_status(f"Loading... {i*20}%"))
    root.after(4200, lambda: set_status("Loading done"))
tk.Button(root, text="FAKE LOADING", font=("DejaVu Sans", 12), command=fake_loading).pack(pady=2)
tip = tk.Label(root, text="", font=("DejaVu Sans", 13), bg="#fff59d")
def on_hover(e):
    tip.config(text="HOVER TOOLTIP: mouse ekhane ache!")
    tip.place(x=200, y=640)
    set_status("hover tooltip shown")
btn.bind("<Enter>", on_hover)
root.mainloop()
