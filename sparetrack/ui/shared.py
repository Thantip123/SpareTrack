import tkinter as tk
from tkinter import ttk, messagebox

# Named Tk fonts: each widget follows live UI zoom.
THAI_FONT = "Tahoma"
THAI_FONT_SIZE = 12
THAI_FONT_NORMAL = "SpareBody"
THAI_FONT_BOLD = "SpareStrong"
THAI_FONT_SMALL = "SpareSmall"
THAI_FONT_LARGE = "SpareLarge"
THAI_FONT_XLARGE = "SpareXL"
THAI_FONT_HEADER = "SpareHeader"
THAI_FONT_TITLE = "SpareTitle"
# Original dialog interface, backed by native Tk dialogs.
class CustomMessageBox:
    @staticmethod
    def showinfo(title, message, master=None):
        return messagebox_native.showinfo(title, message, parent=master)
    @staticmethod
    def showerror(title, message, master=None):
        return messagebox_native.showerror(title, message, parent=master)
    @staticmethod
    def showwarning(title, message, master=None):
        return messagebox_native.showwarning(title, message, parent=master)
    @staticmethod
    def askyesno(title, message, master=None):
        return messagebox_native.askyesno(title, message, parent=master)
    askquestion = askyesno

messagebox_native = messagebox
# Alias expected by legacy UI methods; use native module in wrappers.
messagebox = CustomMessageBox
