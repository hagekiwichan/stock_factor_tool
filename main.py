import tkinter as tk

from app.gui import DCFApp


def main() -> None:
    root = tk.Tk()
    DCFApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
