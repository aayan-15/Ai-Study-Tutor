import os
from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image

from Core.notes_manager import NotesManager
from Core.subject_manager import SubjectManager
from Core.topics import TopicManager
from Gui import theme as t


PREVIEW_CHARS = 220     # text shown on a card before it is cut
FILTER_WIDTH = 220      # subject filter column
SEARCH_DELAY_MS = 200   # wait for typing to pause before searching


def format_date(value):
    """'2026-11-28 14:05:00' -> '28 Nov 2026'. Unknown formats pass through."""
    if not value:
        return ""
    for parse in (datetime.fromisoformat,
                  lambda v: datetime.strptime(v, "%Y-%m-%d %H:%M:%S")):
        try:
            return parse(str(value)).strftime("%-d %b %Y")
        except (ValueError, TypeError):
            continue
    return str(value)


def preview_text(content, limit=PREVIEW_CHARS):
    """First lines of a note, cut on a word, not mid-word."""
    content = " ".join((content or "").split())
    if len(content) <= limit:
        return content
    return content[:limit].rsplit(" ", 1)[0] + "…"


def combo(parent, **kwargs):
    """Read-only dropdown in the theme's field style."""
    return ctk.CTkComboBox(
        parent, height=40, state="readonly",
        corner_radius=t.CONTROL_RADIUS, border_width=1,
        border_color=t.FIELD_BORDER, fg_color=t.CARD,
        button_color=t.RAISED, button_hover_color=t.HAIRLINE,
        dropdown_fg_color=t.CARD, dropdown_hover_color=t.RAISED,
        dropdown_text_color=t.TEXT, text_color=t.TEXT,
        font=t.fonts()["body"], dropdown_font=t.fonts()["body"],
        **kwargs
    )


def textbox(parent, **kwargs):
    return ctk.CTkTextbox(
        parent, wrap="word", corner_radius=t.CONTROL_RADIUS,
        border_width=1, border_color=t.FIELD_BORDER, fg_color=t.CARD,
        text_color=t.TEXT, font=t.fonts()["body"], **kwargs
    )


def grab_when_ready(window):
    """Linux refuses a grab until the window is on screen."""
    def grab():
        try:
            if window.winfo_exists():
                window.grab_set()
        except Exception:
            window.after(100, grab)
    window.after(100, grab)


class NotesFrame(ctk.CTkFrame):

    def __init__(self, parent, user):
        super().__init__(parent, corner_radius=0, fg_color=t.BG)

        self.user = user
        self.user_email = user["email"]

        self.notes_manager = NotesManager()
        self.subject_manager = SubjectManager()
        self.topic_manager = TopicManager()

        self.subjects = []
        self.notes = []

        self.selected_subject_id = None
        self.selected_note = None
        self.note_images = []
        self.pending_delete_id = None
        self._search_job = None

        self._build_page()
        self.refresh_page()

    # Page structure

    def _build_page(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=t.PAGE_X, pady=(40, t.GAP))
        header.grid_columnconfigure(0, weight=1)

        t.label(header, "Notes", "title").grid(row=0, column=0, sticky="w")
        self.summary_label = t.label(header, "", "small", t.TEXT_2)
        self.summary_label.grid(row=1, column=0, sticky="w", pady=(4, 0))

        t.primary_button(header, "New note", self.open_new_note,
                         width=120).grid(row=0, column=1, rowspan=2,
                                         sticky="e")

        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="x", padx=t.PAGE_X, pady=(0, 40))
        main.grid_columnconfigure(0, minsize=FILTER_WIDTH)
        main.grid_columnconfigure(1, minsize=t.GAP)
        main.grid_columnconfigure(2, weight=1)

        # Subject filter
        self.subject_panel = t.card(main)
        self.subject_panel.grid(row=0, column=0, sticky="new")

        t.label(self.subject_panel, "Subjects", "small", t.MUTED).pack(
            anchor="w", padx=20, pady=(16, 8))

        self.subject_list = ctk.CTkFrame(self.subject_panel,
                                         fg_color="transparent")
        self.subject_list.pack(fill="x", padx=8, pady=(0, 8))

        # Notes column
        self.notes_panel = ctk.CTkFrame(main, fg_color="transparent")
        self.notes_panel.grid(row=0, column=2, sticky="new")

        self.search_entry = t.entry(self.notes_panel,
                                    "Search titles and text")
        self.search_entry.pack(fill="x")
        self.search_entry.bind("<KeyRelease>", self._schedule_search)

        heading = ctk.CTkFrame(self.notes_panel, fg_color="transparent")
        heading.pack(fill="x", pady=(t.GAP, 12))
        self.notes_heading = t.label(heading, "All notes", "heading")
        self.notes_heading.pack(side="left")
        self.notes_count = t.label(heading, "", "meta", t.MUTED)
        self.notes_count.pack(side="left", padx=(12, 0), pady=(4, 0))

        self.notes_container = ctk.CTkFrame(self.notes_panel,
                                            fg_color="transparent")
        self.notes_container.pack(fill="x")

    def _schedule_search(self, event=None):
        if self._search_job is not None:
            self.after_cancel(self._search_job)
        self._search_job = self.after(SEARCH_DELAY_MS, self.render_notes)

    # Refresh

    def refresh_page(self):
        self.subjects = self.subject_manager.get_subjects(self.user_email)
        self.notes = self.notes_manager.get_notes(self.user_email)

        count = len(self.notes)
        self.summary_label.configure(
            text=f"{count} {'note' if count == 1 else 'notes'} across "
                 f"{len(self.subjects)} "
                 f"{'subject' if len(self.subjects) == 1 else 'subjects'}"
            if count else "Text and image notes, filed by subject and topic"
        )

        self.render_subjects()
        self.render_notes()

    # Subject filter

    def render_subjects(self):
        for widget in self.subject_list.winfo_children():
            widget.destroy()

        counts = {}
        for note in self.notes:
            counts[note["subject_id"]] = counts.get(note["subject_id"], 0) + 1

        self._subject_button("All notes", None, len(self.notes))
        for subject in self.subjects:
            self._subject_button(subject["name"], subject["id"],
                                 counts.get(subject["id"], 0))

    def _subject_button(self, name, subject_id, count):
        """Filter row: the active one is a surface step with a hairline."""
        active = self.selected_subject_id == subject_id

        row = ctk.CTkFrame(
            self.subject_list,
            height=36,
            corner_radius=t.CONTROL_RADIUS,
            fg_color=t.RAISED if active else t.CARD,
            border_width=1,
            border_color=t.HAIRLINE if active else t.CARD
        )
        row.pack(fill="x", pady=(0, 2))
        row.pack_propagate(False)

        name_label = t.label(row, name, "body",
                             t.TEXT if active else t.TEXT_2)
        name_label.pack(side="left", padx=12)
        count_label = t.label(row, str(count), "meta", t.MUTED, anchor="e")
        count_label.pack(side="right", padx=12)

        def enter(event):
            if not active:
                row.configure(fg_color=t.RAISED, border_color=t.RAISED)

        def leave(event):
            if not active:
                row.configure(fg_color=t.CARD, border_color=t.CARD)

        for widget in (row, name_label, count_label):
            widget.bind("<Button-1>",
                        lambda event, sid=subject_id: self.select_subject(sid))
            widget.bind("<Enter>", enter)
            widget.bind("<Leave>", leave)
            widget.configure(cursor="hand2")

    def select_subject(self, subject_id):
        self.selected_subject_id = subject_id
        self.render_subjects()
        self.render_notes()

    # Notes

    def _subject_name(self, subject_id, default="Unknown subject"):
        return next((s["name"] for s in self.subjects
                     if s["id"] == subject_id), default)

    def render_notes(self):
        self._search_job = None

        for widget in self.notes_container.winfo_children():
            widget.destroy()
        self.note_images.clear()

        query = self.search_entry.get().strip()
        if query:
            filtered = self.notes_manager.search_notes(self.user_email, query)
        else:
            filtered = self.notes

        if self.selected_subject_id:
            filtered = [note for note in filtered
                        if note["subject_id"] == self.selected_subject_id]

        self.notes_heading.configure(
            text=self._subject_name(self.selected_subject_id, "Subject")
            if self.selected_subject_id else "All notes"
        )
        count = len(filtered)
        self.notes_count.configure(
            text=f"{count} {'note' if count == 1 else 'notes'}")

        if not filtered:
            empty = t.card(self.notes_container)
            empty.pack(fill="x")
            if query:
                title = "No notes match that search"
                hint = "Try another word, or clear the search"
            elif self.selected_subject_id:
                title = "No notes for this subject yet"
                hint = "Use New note to add the first one"
            else:
                title = "No notes yet"
                hint = ("Keep text notes or photos of your notebook, filed "
                        "by subject and topic")
            t.label(empty, title, "body").pack(
                anchor="w", padx=t.CARD_PAD, pady=(t.CARD_PAD, 4))
            t.label(empty, hint, "small", t.MUTED).pack(
                anchor="w", padx=t.CARD_PAD, pady=(0, t.CARD_PAD))
            return

        # One topic lookup per subject, not one per card
        topic_names = {}
        for note in filtered:
            sid = note["subject_id"]
            if sid not in topic_names:
                topic_names[sid] = {
                    topic["id"]: topic["name"]
                    for topic in self.topic_manager.get_topics(
                        sid, self.user_email)
                }

        for note in reversed(filtered):
            self._create_note_card(note, topic_names)

    def _create_note_card(self, note, topic_names=None):
        card = t.card(self.notes_container)
        card.pack(fill="x", pady=(0, 12))

        # Title and where it is filed
        t.label(card, note["title"], "heading").pack(
            anchor="w", padx=t.CARD_PAD, pady=(20, 0))

        if topic_names is None:
            topic_names = {note["subject_id"]: {
                topic["id"]: topic["name"]
                for topic in self.topic_manager.get_topics(
                    note["subject_id"], self.user_email)
            }}
        topic_name = topic_names.get(note["subject_id"], {}).get(
            note["topic_id"], "Unknown topic")
        t.label(card,
                f"{self._subject_name(note['subject_id'])}  ·  {topic_name}",
                "small", t.MUTED).pack(anchor="w", padx=t.CARD_PAD,
                                       pady=(4, 0))

        # Body
        if note["type"] == "text":
            text = preview_text(note.get("content", ""))
            if text:
                t.label(card, text, "body", t.TEXT_2, height=0,
                        wraplength=640).pack(anchor="w", padx=t.CARD_PAD,
                                             pady=(12, 0))
        else:
            self._show_image_thumbnail(card, note)

        # Footer
        footer = ctk.CTkFrame(card, fg_color="transparent")
        footer.pack(fill="x", padx=t.CARD_PAD, pady=(12, 16))

        kind = "Image" if note["type"] == "image" else "Text"
        updated = format_date(note.get("updated_at"))
        t.label(footer, f"{kind}  ·  Updated {updated}" if updated else kind,
                "meta", t.MUTED).pack(side="left")

        actions = ctk.CTkFrame(footer, fg_color="transparent")
        actions.pack(side="right")

        t.text_button(actions, "Open", lambda n=note: self.open_note(n),
                      color=t.ACCENT).pack(side="left")
        t.text_button(actions, "Edit",
                      lambda n=note: self.edit_note(n)).pack(
            side="left", padx=(4, 0))

        delete_button = t.text_button(actions, "Delete", None)
        delete_button.configure(
            command=lambda n=note, b=delete_button: self.delete_note(n, b))
        delete_button.pack(side="left", padx=(4, 0))

    # Images

    def _load_image(self, path, max_size):
        """Returns a CTkImage, or None with a reason."""
        if not path or not os.path.exists(path):
            return None, "Image file not found"
        try:
            image = Image.open(path)
            image.thumbnail(max_size)
            return ctk.CTkImage(light_image=image, dark_image=image,
                                size=image.size), ""
        except Exception:
            return None, "This image can't be shown"

    def _show_image_thumbnail(self, parent, note):
        photo, reason = self._load_image(note.get("image_path", ""),
                                         (600, 220))
        if photo is None:
            t.label(parent, reason, "small", t.MUTED).pack(
                anchor="w", padx=t.CARD_PAD, pady=(12, 0))
            return

        self.note_images.append(photo)
        ctk.CTkLabel(parent, text="", image=photo).pack(
            anchor="w", padx=t.CARD_PAD, pady=(16, 0))

    # Note menu (kept for callers that still use it)

    def open_note_menu(self, note):
        menu = ctk.CTkToplevel(self)
        menu.title("Note options")
        menu.geometry("240x160")
        menu.resizable(False, False)
        menu.configure(fg_color=t.BG)
        menu.transient(self.winfo_toplevel())
        grab_when_ready(menu)

        t.label(menu, note["title"], "heading").pack(
            anchor="w", padx=20, pady=(20, 12))
        t.secondary_button(
            menu, "Edit",
            lambda: self._menu_action(menu, self.edit_note, note)
        ).pack(fill="x", padx=20, pady=(0, 8))
        t.secondary_button(
            menu, "Delete",
            lambda: self._menu_action(menu, self.delete_note, note),
            text_color=t.NEGATIVE
        ).pack(fill="x", padx=20)

    def _menu_action(self, menu, callback, note):
        menu.grab_release()
        menu.destroy()
        callback(note)

    # Open note

    def open_note(self, note):
        self.selected_note = note

        window = ctk.CTkToplevel(self)
        window.title(note["title"])
        window.geometry("760x620")
        window.minsize(560, 460)
        window.configure(fg_color=t.BG)
        window.transient(self.winfo_toplevel())

        header = ctk.CTkFrame(window, fg_color="transparent")
        header.pack(fill="x", padx=t.PAGE_X, pady=(t.PAGE_X, 16))
        t.label(header, note["title"], "title", height=0,
                wraplength=640).pack(anchor="w")

        updated = format_date(note.get("updated_at"))
        meta = self._subject_name(note["subject_id"])
        if updated:
            meta += f"  ·  Updated {updated}"
        t.label(header, meta, "small", t.TEXT_2).pack(anchor="w",
                                                      pady=(4, 0))

        # Buttons first, at the bottom, so they never get pushed off
        buttons = ctk.CTkFrame(window, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=t.PAGE_X,
                     pady=(16, t.PAGE_X))
        t.primary_button(buttons, "Close", window.destroy,
                         width=96).pack(side="right")
        t.secondary_button(
            buttons, "Edit",
            lambda: (window.destroy(), self.edit_note(note)),
            width=96
        ).pack(side="right", padx=(0, 8))

        if note["type"] == "text":
            box = textbox(window)
            box.pack(fill="both", expand=True, padx=t.PAGE_X)
            box.insert("1.0", note.get("content", ""))
            box.configure(state="disabled")
        else:
            self._show_full_image(window, note)

    def _show_full_image(self, parent, note):
        path = note.get("image_path", "")
        frame = ctk.CTkScrollableFrame(
            parent, fg_color=t.CARD, corner_radius=t.RADIUS,
            border_width=1, border_color=t.HAIRLINE,
            scrollbar_button_color=t.FIELD_BORDER,
            scrollbar_button_hover_color=t.HAIRLINE
        )
        frame.pack(fill="both", expand=True, padx=t.PAGE_X)

        if not path or not os.path.exists(path):
            t.label(frame, "Image file not found", "small", t.MUTED).pack(
                pady=40)
            return

        try:
            image = Image.open(path)
            ratio = min(650 / image.width, 1)
            size = (int(image.width * ratio), int(image.height * ratio))
            photo = ctk.CTkImage(light_image=image, dark_image=image,
                                 size=size)
            label = ctk.CTkLabel(frame, text="", image=photo)
            label.image = photo
            label.pack(pady=16)
        except Exception:
            t.label(frame, "This image can't be shown", "small",
                    t.MUTED).pack(pady=40)

    # Create note

    def open_new_note(self):
        self.open_note_editor()

    # Note editor

    def open_note_editor(self, note=None):
        is_edit = note is not None

        window = ctk.CTkToplevel(self)
        window.title("Edit note" if is_edit else "New note")
        window.geometry("640x700")
        window.minsize(560, 600)
        window.configure(fg_color=t.BG)
        window.transient(self.winfo_toplevel())
        grab_when_ready(window)

        t.label(window, "Edit note" if is_edit else "New note",
                "title").pack(anchor="w", padx=t.PAGE_X,
                              pady=(t.PAGE_X, t.GAP))

        # Bottom bar first, so it stays visible however tall the form gets
        bottom = ctk.CTkFrame(window, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=t.PAGE_X,
                    pady=(16, t.PAGE_X))
        error_label = t.label(bottom, "", "small", t.NEGATIVE)
        error_label.pack(side="left")

        form = ctk.CTkFrame(window, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=t.PAGE_X)

        def field_label(parent, text, top=16):
            t.label(parent, text, "small", t.TEXT_2).pack(
                anchor="w", pady=(top, 4))

        # Subject and topic side by side
        where = ctk.CTkFrame(form, fg_color="transparent")
        where.pack(fill="x")
        where.grid_columnconfigure((0, 2), weight=1, uniform="where")
        where.grid_columnconfigure(1, minsize=12)

        subject_options = {s["name"]: s["id"] for s in self.subjects}

        subject_box = ctk.CTkFrame(where, fg_color="transparent")
        subject_box.grid(row=0, column=0, sticky="ew")
        field_label(subject_box, "Subject", top=0)
        subject_combo = combo(subject_box,
                              values=list(subject_options.keys()))
        subject_combo.pack(fill="x")
        subject_combo.set("")

        topic_box = ctk.CTkFrame(where, fg_color="transparent")
        topic_box.grid(row=0, column=2, sticky="ew")
        field_label(topic_box, "Topic", top=0)
        topic_combo = combo(topic_box, values=[])
        topic_combo.pack(fill="x")
        topic_combo.set("")

        def load_topics(subject_name=None):
            subject_id = subject_options.get(subject_name
                                             or subject_combo.get())
            if not subject_id:
                topic_combo.topic_options = {}
                topic_combo.configure(values=[])
                topic_combo.set("")
                return

            topics = self.topic_manager.get_topics(subject_id,
                                                   self.user_email)
            topic_values = {topic["name"]: topic["id"] for topic in topics}
            topic_combo.topic_options = topic_values
            topic_combo.configure(values=list(topic_values.keys()))
            topic_combo.set("")

        subject_combo.configure(command=load_topics)

        # Title
        field_label(form, "Title")
        title_entry = t.entry(form, "Like: Normal forms, with examples")
        title_entry.pack(fill="x")

        # Type, only when creating
        note_type = note["type"] if is_edit else "text"
        type_var = ctk.StringVar(value=note_type)

        if not is_edit:
            field_label(form, "Type")
            ctk.CTkSegmentedButton(
                form,
                values=["Text", "Image"],
                height=36,
                corner_radius=t.CONTROL_RADIUS,
                font=t.fonts()["body"],
                fg_color=t.RAISED,
                selected_color=t.CARD,
                selected_hover_color=t.CARD,
                unselected_color=t.RAISED,
                unselected_hover_color=t.HAIRLINE,
                text_color=t.TEXT,
                command=lambda value: (type_var.set(value.lower()),
                                       switch_type()),
            ).pack(anchor="w")
            form.winfo_children()[-1].set("Text")

        content_area = ctk.CTkFrame(form, fg_color="transparent")
        content_area.pack(fill="both", expand=True)

        editor = {"textbox": None, "image_label": None}
        selected_image = [None]
        if is_edit and note["type"] == "image":
            selected_image[0] = note["image_path"]

        def switch_type():
            for widget in content_area.winfo_children():
                widget.destroy()
            editor["textbox"] = None
            editor["image_label"] = None

            if type_var.get() == "text":
                field_label(content_area, "Note")
                box = textbox(content_area, height=160)
                box.pack(fill="both", expand=True)
                if is_edit and note["type"] == "text":
                    box.insert("1.0", note.get("content", ""))
                editor["textbox"] = box
            else:
                field_label(content_area, "Image")
                image_label = ctk.CTkLabel(
                    content_area, text="No image chosen",
                    fg_color=t.RAISED, corner_radius=t.CONTROL_RADIUS,
                    text_color=t.MUTED, font=t.fonts()["small"], height=160
                )
                image_label.pack(fill="both", expand=True)
                editor["image_label"] = image_label
                if selected_image[0]:
                    show_preview(selected_image[0])
                t.secondary_button(content_area, "Choose image",
                                   choose_image, width=140).pack(
                    anchor="w", pady=(12, 0))

        def show_preview(path):
            photo, reason = self._load_image(path, (480, 200))
            label = editor["image_label"]
            if label is None:
                return
            if photo is None:
                label.configure(text=reason, image="")
                return
            label.configure(text="", image=photo)
            label.image = photo

        def choose_image():
            path = filedialog.askopenfilename(
                title="Choose an image",
                parent=window,
                filetypes=[("Image files",
                            "*.png *.jpg *.jpeg *.webp *.bmp")]
            )
            if path:
                selected_image[0] = path
                show_preview(path)

        switch_type()

        # Fill in an existing note, or the subject being filtered
        if is_edit:
            title_entry.insert(0, note["title"])
            subject_name = self._subject_name(note["subject_id"], "")
            subject_combo.set(subject_name)
            load_topics(subject_name)
            topic_name = next(
                (name for name, tid in
                 getattr(topic_combo, "topic_options", {}).items()
                 if tid == note["topic_id"]), "")
            topic_combo.set(topic_name)
        elif self.selected_subject_id:
            selected = self._subject_name(self.selected_subject_id, "")
            subject_combo.set(selected)
            load_topics(selected)

        def fail(message):
            error_label.configure(text=(message or "").rstrip("!."))

        def save():
            subject_id = subject_options.get(subject_combo.get())
            topic_id = getattr(topic_combo, "topic_options", {}).get(
                topic_combo.get())
            title = title_entry.get().strip()

            if not subject_id:
                return fail("Choose a subject")
            if not topic_id:
                return fail("Choose a topic")
            if not title:
                return fail("Give the note a title")

            if type_var.get() == "text":
                content = editor["textbox"].get("1.0", "end-1c").strip()
                if is_edit:
                    success, message = self.notes_manager.update_text_note(
                        note["id"], self.user_email, subject_id, topic_id,
                        title, content)
                else:
                    success, message = self.notes_manager.add_text_note(
                        self.user_email, subject_id, topic_id, title,
                        content)
            else:
                image_path = selected_image[0]
                if not image_path:
                    return fail("Choose an image")

                if is_edit:
                    success, message = self.notes_manager.update_image_note(
                        note["id"], self.user_email, subject_id, topic_id,
                        title)
                    if success and image_path != note["image_path"]:
                        success, message = self.notes_manager.replace_image(
                            note["id"], self.user_email, image_path)
                else:
                    success, message = self.notes_manager.add_image_note(
                        self.user_email, subject_id, topic_id, title,
                        image_path)

            if success:
                window.grab_release()
                window.destroy()
                self.refresh_page()
            else:
                fail(message)

        t.primary_button(bottom, "Save note", save,
                         width=120).pack(side="right")
        t.secondary_button(bottom, "Cancel", window.destroy,
                           width=96).pack(side="right", padx=(0, 8))

    # Edit note

    def edit_note(self, note):
        self.open_note_editor(note)

    # Delete note

    def delete_note(self, note, button=None):
        # From a card: first click asks, a second within four seconds
        # deletes, the same as subjects and topics
        if button is not None and self.pending_delete_id != note["id"]:
            self.pending_delete_id = note["id"]
            button.configure(text="Confirm delete", text_color=t.NEGATIVE,
                             hover_color=t.NEGATIVE_SOFT)
            self.after(4000, lambda: self._reset_delete(note["id"], button))
            return

        self.pending_delete_id = None
        success, message = self.notes_manager.delete_note(note["id"],
                                                          self.user_email)
        if success:
            self.refresh_page()
        else:
            self.summary_label.configure(
                text=(message or "Couldn't delete that note").rstrip("!."),
                text_color=t.NEGATIVE)

    def _reset_delete(self, note_id, button):
        if self.pending_delete_id == note_id:
            self.pending_delete_id = None
        if button.winfo_exists():
            button.configure(text="Delete", text_color=t.TEXT_2,
                             hover_color=t.RAISED)