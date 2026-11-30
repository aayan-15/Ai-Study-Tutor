import customtkinter as ctk

from Core.topics import TopicManager
from Gui import theme as t


class TopicsFrame(ctk.CTkFrame):

    def __init__(self, parent, user, subject, on_back):
        super().__init__(parent, corner_radius=0, fg_color=t.BG)

        self.user = user
        self.subject = subject
        self.on_back = on_back

        self.topic_manager = TopicManager()
        self.editing_topic_id = None
        self.pending_delete_id = None

        self.build_interface()
        self.load_topic_cards()

    # Layout

    def build_interface(self):
        # Header: back link, subject name, and its progress
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=t.PAGE_X, pady=(32, t.GAP))

        t.text_button(header, "← Subjects", self.on_back,
                      height=28).pack(anchor="w", pady=(0, 12))

        t.label(header, self.subject["name"], "title").pack(anchor="w")
        description = self.subject.get("description") or ""
        if description:
            t.label(header, description, "small", t.TEXT_2,
                    wraplength=640).pack(anchor="w", pady=(4, 0))

        # Rebuilt on every load, since the tick bar draws a fixed count
        self.progress_box = ctk.CTkFrame(header, fg_color="transparent")
        self.progress_box.pack(fill="x", pady=(20, 0))

        # Add / edit form
        self.form = t.card(self)
        self.form.pack(fill="x", padx=t.PAGE_X)

        self.form_title = t.label(self.form, "New topic", "heading")
        self.form_title.pack(anchor="w", padx=t.CARD_PAD,
                             pady=(t.CARD_PAD, 12))

        fields = ctk.CTkFrame(self.form, fg_color="transparent")
        fields.pack(fill="x", padx=t.CARD_PAD, pady=(0, t.CARD_PAD))
        fields.grid_columnconfigure(0, weight=2, uniform="fields")
        fields.grid_columnconfigure(1, weight=3, uniform="fields")

        self.name_entry = t.entry(fields, "Name, like Normalization")
        self.name_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.name_entry.bind("<Return>", lambda event: self.save_topic())

        self.description_entry = t.entry(fields, "Description (optional)")
        self.description_entry.grid(row=0, column=1, sticky="ew",
                                    padx=(0, 12))
        self.description_entry.bind("<Return>",
                                    lambda event: self.save_topic())

        self.save_button = t.primary_button(
            fields, "Add topic", self.save_topic, width=128)
        self.save_button.grid(row=0, column=2)

        self.cancel_button = t.secondary_button(
            fields, "Cancel", self.clear_form, width=88)

        # Shown under the fields only when there is something to say
        self.message_label = t.label(self.form, "", "small")

        # Topic list
        t.label(self, "Topics", "heading").pack(
            anchor="w", padx=t.PAGE_X, pady=(32, 12))

        self.topics_container = t.card(self)
        self.topics_container.pack(fill="x", padx=t.PAGE_X, pady=(0, 40))

    def _build_progress(self, completed, total):
        for widget in self.progress_box.winfo_children():
            widget.destroy()

        if not total:
            t.label(self.progress_box, "No topics yet", "meta",
                    t.MUTED).pack(anchor="w")
            return

        t.tick_bar(self.progress_box, completed, total).pack(fill="x")
        percent = round(completed / total * 100)
        t.label(self.progress_box,
                f"{completed} of {total} topics completed  ·  {percent}%",
                "meta", t.MUTED).pack(anchor="w", pady=(8, 0))

    # Data

    def save_topic(self):
        name = self.name_entry.get().strip()
        description = self.description_entry.get().strip()

        if self.editing_topic_id:
            success, message = self.topic_manager.update_topic(
                self.editing_topic_id, self.subject["id"],
                self.user["email"], name, description
            )
        else:
            success, message = self.topic_manager.add_topic(
                self.subject["id"], self.user["email"], name, description
            )

        if success:
            self.clear_form()
            self.load_topic_cards()
        self.show_message(message, success)

    def load_topic_cards(self):
        for widget in self.topics_container.winfo_children():
            widget.destroy()

        topics = self.topic_manager.get_topics(
            self.subject["id"], self.user["email"]
        )

        completed = sum(1 for topic in topics if topic.get("completed"))
        self._build_progress(completed, len(topics))

        if not topics:
            t.label(self.topics_container, "No topics yet", "body").pack(
                anchor="w", padx=t.CARD_PAD, pady=(t.CARD_PAD, 4))
            t.label(
                self.topics_container,
                "Add the first one above. Tick it off here once you've "
                "studied it",
                "small", t.MUTED
            ).pack(anchor="w", padx=t.CARD_PAD, pady=(0, t.CARD_PAD))
            return

        for index, topic in enumerate(topics):
            if index:
                t.divider(self.topics_container, padx=t.CARD_PAD)
            self.create_topic_card(topic, last=index == len(topics) - 1)

    def create_topic_card(self, topic, last=False):
        """One row: a tick box, the name and description, and actions."""
        completed = bool(topic.get("completed", False))

        row = ctk.CTkFrame(self.topics_container, fg_color="transparent")
        row.pack(fill="x", padx=t.CARD_PAD,
                 pady=(16, 20 if last else 16))
        row.grid_columnconfigure(1, weight=1)

        # Ticking the box is how a topic gets completed, the same tick
        # that fills a block in the progress bar
        box = ctk.CTkCheckBox(
            row, text="", width=20, checkbox_width=20, checkbox_height=20,
            corner_radius=4, border_width=1,
            border_color=t.FIELD_BORDER, hover_color=t.ACCENT_HOVER,
            fg_color=t.ACCENT, checkmark_color="#FFFFFF",
            command=lambda tp=topic: self.toggle_topic_completion(tp)
        )
        if completed:
            box.select()
        box.grid(row=0, column=0, sticky="n", padx=(0, 16), pady=(0, 0))

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.grid(row=0, column=1, sticky="w")

        t.label(info, topic["name"], "body",
                t.TEXT_2 if completed else t.TEXT).pack(anchor="w")
        description = topic.get("description") or ""
        if description:
            t.label(info, description, "small", t.MUTED,
                    wraplength=520).pack(anchor="w", pady=(4, 0))

        actions = ctk.CTkFrame(row, fg_color="transparent")
        actions.grid(row=0, column=2, sticky="e", padx=(32, 0))

        t.text_button(actions, "Edit",
                      lambda tp=topic: self.edit_topic(tp)).pack(side="left")

        delete_button = t.text_button(actions, "Delete", None)
        delete_button.configure(
            command=lambda tp=topic, b=delete_button: self.delete_topic(tp, b)
        )
        delete_button.pack(side="left", padx=(4, 0))

    # Actions

    def toggle_topic_completion(self, topic):
        success, result = self.topic_manager.toggle_completion(
            topic["id"], self.subject["id"], self.user["email"]
        )

        if success:
            # The tick box and the bar show the change, no message needed
            self.load_topic_cards()
        else:
            self.show_message(result if isinstance(result, str)
                              else "Couldn't update that topic", False)
            self.load_topic_cards()

    def edit_topic(self, topic):
        self.editing_topic_id = topic["id"]

        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, topic["name"])
        self.description_entry.delete(0, "end")
        self.description_entry.insert(0, topic.get("description") or "")

        self.form_title.configure(text=f"Edit {topic['name']}")
        self.save_button.configure(text="Save changes")
        self.cancel_button.grid(row=0, column=3, padx=(8, 0))
        self.show_message("")
        self.name_entry.focus_set()

    def delete_topic(self, topic, button=None):
        # First click asks, second click within four seconds deletes
        if button is not None and self.pending_delete_id != topic["id"]:
            self.pending_delete_id = topic["id"]
            button.configure(text="Confirm delete", text_color=t.NEGATIVE,
                             hover_color=t.NEGATIVE_SOFT)
            self.after(4000, lambda: self._reset_delete(topic["id"], button))
            return

        self.pending_delete_id = None
        success, message = self.topic_manager.delete_topic(
            topic["id"], self.subject["id"], self.user["email"]
        )

        if success:
            if self.editing_topic_id == topic["id"]:
                self.clear_form()
            self.load_topic_cards()
        self.show_message(message, success)

    def _reset_delete(self, topic_id, button):
        if self.pending_delete_id == topic_id:
            self.pending_delete_id = None
        if button.winfo_exists():
            button.configure(text="Delete", text_color=t.TEXT_2,
                             hover_color=t.RAISED)

    def clear_form(self):
        self.editing_topic_id = None

        self.name_entry.delete(0, "end")
        self.description_entry.delete(0, "end")

        self.form_title.configure(text="New topic")
        self.save_button.configure(text="Add topic")
        self.cancel_button.grid_forget()
        self.show_message("")

    def show_message(self, text, success=True):
        """Status line under the form, hidden when empty."""
        text = (text or "").strip().rstrip("!.")
        if not text:
            self.message_label.pack_forget()
            return

        self.message_label.configure(
            text=text, text_color=t.POSITIVE if success else t.NEGATIVE
        )
        self.message_label.pack(anchor="w", padx=t.CARD_PAD, pady=(0, 20))