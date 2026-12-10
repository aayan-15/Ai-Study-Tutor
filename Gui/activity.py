from datetime import datetime, timedelta

import customtkinter as ctk

from Core.activity import ActivityManager
from Gui import theme as t


def _parse(value):
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _day_label(moment):
    """'Today', 'Yesterday', or '24 Nov 2026'."""
    if moment is None:
        return "Earlier"
    today = datetime.now().date()
    if moment.date() == today:
        return "Today"
    if moment.date() == today - timedelta(days=1):
        return "Yesterday"
    return f"{moment.day} {moment.strftime('%b %Y')}"


class ActivityFrame(ctk.CTkFrame):

    def __init__(self, parent, user, on_back):
        super().__init__(parent, corner_radius=0, fg_color=t.BG)

        self.user = user
        self.on_back = on_back

        self.activity_manager = ActivityManager()

        self.build_interface()
        self.load_activities()

    def build_interface(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=t.PAGE_X, pady=(32, 8))

        t.text_button(header, "← Overview", self.on_back,
                      height=28).pack(anchor="w", pady=(0, 12))
        t.label(header, "Activity", "title").pack(anchor="w")
        self.summary_label = t.label(header, "", "small", t.TEXT_2)
        self.summary_label.pack(anchor="w", pady=(4, 0))

        # Plain frame: the dashboard already scrolls the page
        self.activities_container = ctk.CTkFrame(self,
                                                 fg_color="transparent")
        self.activities_container.pack(fill="x", padx=t.PAGE_X,
                                       pady=(0, 40))

    def load_activities(self):
        for widget in self.activities_container.winfo_children():
            widget.destroy()

        activities = self.activity_manager.get_activities(self.user["email"])

        if not activities:
            self.summary_label.configure(
                text="Everything you add, complete or quiz on shows up here")
            card = t.card(self.activities_container)
            card.pack(fill="x", pady=(t.GAP, 0))
            t.label(card, "No activity yet", "body").pack(
                anchor="w", padx=t.CARD_PAD, pady=(t.CARD_PAD, 4))
            t.label(card, "Add a subject or take a quiz to get started",
                    "small", t.MUTED).pack(anchor="w", padx=t.CARD_PAD,
                                           pady=(0, t.CARD_PAD))
            return

        count = len(activities)
        self.summary_label.configure(
            text=f"{count:,} {'entry' if count == 1 else 'entries'}, "
                 f"newest first")

        # One card per day, so a long history reads in chunks
        groups = []
        for activity in activities:
            moment = _parse(activity.get("created_at"))
            day = _day_label(moment)
            if not groups or groups[-1][0] != day:
                groups.append((day, []))
            groups[-1][1].append((activity, moment))

        for day, items in groups:
            heading = ctk.CTkFrame(self.activities_container,
                                   fg_color="transparent")
            heading.pack(fill="x", pady=(t.GAP, 8))
            t.label(heading, day, "small", t.TEXT_2).pack(side="left")
            t.label(heading, str(len(items)), "meta", t.MUTED).pack(
                side="left", padx=(8, 0), pady=(2, 0))

            card = t.card(self.activities_container)
            card.pack(fill="x")
            for index, (activity, moment) in enumerate(items):
                if index:
                    t.divider(card, padx=t.CARD_PAD)
                self.create_activity_item(
                    activity, parent=card, moment=moment,
                    last=index == len(items) - 1, first=index == 0)

    def create_activity_item(self, activity, parent=None, moment=None,
                             first=True, last=True):
        """One row: what it was, what happened, and when."""
        parent = parent or self.activities_container
        if moment is None:
            moment = _parse(activity.get("created_at"))

        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=t.CARD_PAD,
                 pady=(16 if first else 12, 16 if last else 12))
        row.grid_columnconfigure(0, weight=1)

        t.label(row, activity["item_name"], "body").grid(
            row=0, column=0, sticky="w")

        secondary = activity["action"]
        if activity.get("details"):
            secondary += f"  ·  {activity['details']}"
        t.label(row, secondary, "small", t.TEXT_2, height=0,
                wraplength=560).grid(row=1, column=0, sticky="w",
                                     pady=(2, 0))

        time_text = (moment.strftime("%H:%M") if moment
                     else str(activity.get("created_at", "")))
        t.label(row, time_text, "meta", t.MUTED, anchor="e").grid(
            row=0, column=1, rowspan=2, sticky="e", padx=(16, 0))