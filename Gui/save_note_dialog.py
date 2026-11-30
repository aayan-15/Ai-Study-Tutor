import customtkinter as ctk

from Core.notes_manager import NotesManager
from Core.subject_manager import SubjectManager
from Core.topics import TopicManager
from Gui import theme as t
from Gui.notes import combo, textbox, grab_when_ready


class SaveToNoteDialog(ctk.CTkToplevel):
    """Same layout as the New note editor, prefilled with an AI answer."""

    def __init__(self, parent, user_email, title="", content="",
                 on_saved=None):
        super().__init__(parent)

        self.user_email = user_email
        self.on_saved = on_saved

        self.notes_manager = NotesManager()
        self.topic_manager = TopicManager()
        subjects = SubjectManager().get_subjects(user_email)

        self.subject_ids = {s["name"]: s["id"] for s in subjects}
        self.topic_ids = {}

        self.title("Save to notes")
        self.geometry("640x700")
        self.minsize(560, 600)
        self.configure(fg_color=t.BG)
        self.transient(parent.winfo_toplevel())
        grab_when_ready(self)

        t.label(self, "Save to notes", "title").pack(
            anchor="w", padx=t.PAGE_X, pady=(t.PAGE_X, t.GAP))

        # Bottom bar first, so it stays visible however tall the form gets
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=t.PAGE_X,
                    pady=(16, t.PAGE_X))

        if not subjects:
            t.label(
                self,
                "You have no subjects yet. Add a subject and a topic "
                "first, then save this note.",
                "body", t.TEXT_2, height=0, wraplength=560
            ).pack(anchor="w", padx=t.PAGE_X)
            t.primary_button(bottom, "Close", self.destroy,
                             width=96).pack(side="right")
            return

        self.error_label = t.label(bottom, "", "small", t.NEGATIVE)
        self.error_label.pack(side="left")

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=t.PAGE_X)

        def field_label(parent, text, top=16):
            t.label(parent, text, "small", t.TEXT_2).pack(
                anchor="w", pady=(top, 4))

        # Subject and topic side by side
        where = ctk.CTkFrame(form, fg_color="transparent")
        where.pack(fill="x")
        where.grid_columnconfigure((0, 2), weight=1, uniform="where")
        where.grid_columnconfigure(1, minsize=12)

        subject_box = ctk.CTkFrame(where, fg_color="transparent")
        subject_box.grid(row=0, column=0, sticky="ew")
        field_label(subject_box, "Subject", top=0)
        self.subject_combo = combo(subject_box,
                                   values=list(self.subject_ids))
        self.subject_combo.pack(fill="x")
        self.subject_combo.configure(command=self._load_topics)

        topic_box = ctk.CTkFrame(where, fg_color="transparent")
        topic_box.grid(row=0, column=2, sticky="ew")
        field_label(topic_box, "Topic", top=0)
        self.topic_combo = combo(topic_box, values=[])
        self.topic_combo.pack(fill="x")

        # Title
        field_label(form, "Title")
        self.title_entry = t.entry(form, "Like: Normal forms, with examples")
        self.title_entry.pack(fill="x")
        self.title_entry.insert(0, title)

        # Content
        field_label(form, "Note")
        self.content_box = textbox(form, height=160)
        self.content_box.pack(fill="both", expand=True)
        self.content_box.insert("1.0", content)

        # Buttons
        t.primary_button(bottom, "Save note", self._save,
                         width=120).pack(side="right")
        t.secondary_button(bottom, "Cancel", self.destroy,
                           width=96).pack(side="right", padx=(0, 8))

        # Start on the first subject
        first = list(self.subject_ids)[0]
        self.subject_combo.set(first)
        self._load_topics(first)

    # Topics

    def _load_topics(self, subject_name=None):
        subject_id = self.subject_ids.get(
            subject_name or self.subject_combo.get())

        topics = (self.topic_manager.get_topics(subject_id, self.user_email)
                  if subject_id else [])

        self.topic_ids = {topic["name"]: topic["id"] for topic in topics}
        names = list(self.topic_ids)

        self.topic_combo.configure(values=names)
        self.topic_combo.set(names[0] if names else "")

    # Save

    def _fail(self, message):
        self.error_label.configure(text=(message or "").rstrip("!."))

    def _save(self):
        subject_id = self.subject_ids.get(self.subject_combo.get())
        topic_id = self.topic_ids.get(self.topic_combo.get())
        title = self.title_entry.get().strip()
        content = self.content_box.get("1.0", "end-1c").strip()

        if not subject_id:
            return self._fail("Choose a subject")
        if not topic_id:
            return self._fail("This subject has no topics yet. "
                              "Add one or pick another subject")
        if not title:
            return self._fail("Give the note a title")

        success, message = self.notes_manager.add_text_note(
            self.user_email, subject_id, topic_id, title, content
        )

        if not success:
            return self._fail(message)

        self.grab_release()
        self.destroy()

        if self.on_saved:
            self.on_saved(message)