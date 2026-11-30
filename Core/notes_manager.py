import json
import shutil
import uuid

from pathlib import Path
from datetime import datetime

from Core.activity import ActivityManager
from Core.subject_manager import SubjectManager
from Core.topics import TopicManager


class NotesManager:

    def __init__(self):

        self.data_file = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "notes.json"
        )

        self.images_dir = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "notes_images"
        )

        self.data_file.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.images_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        if not self.data_file.exists():
            self.save_notes([])

        self.activity_manager = ActivityManager()
        self.subject_manager = SubjectManager()
        self.topic_manager = TopicManager()

    # =========================================================
    # LOAD / SAVE
    # =========================================================

    def load_notes(self):

        try:
            with open(
                self.data_file,
                "r",
                encoding="utf-8"
            ) as file:

                return json.load(file)

        except (
            FileNotFoundError,
            json.JSONDecodeError
        ):
            return []

    def save_notes(self, notes):

        with open(
            self.data_file,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                notes,
                file,
                indent=4,
                ensure_ascii=False
            )

    # =========================================================
    # HELPERS
    # =========================================================

    def _get_timestamp(self):

        return datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    def _get_subject_name(
        self,
        subject_id,
        user_email
    ):

        subjects = self.subject_manager.get_subjects(
            user_email
        )

        for subject in subjects:

            if subject["id"] == subject_id:
                return subject["name"]

        return "Unknown subject"

    def _get_topic_name(
        self,
        subject_id,
        topic_id,
        user_email
    ):

        topics = self.topic_manager.get_topics(
            subject_id,
            user_email
        )

        for topic in topics:

            if topic["id"] == topic_id:
                return topic["name"]

        return "Unknown topic"

    # =========================================================
    # ADD TEXT NOTE
    # =========================================================

    def add_text_note(
        self,
        user_email,
        subject_id,
        topic_id,
        title,
        content
    ):

        title = title.strip()
        content = content.strip()

        if not title:
            return False, "Note title is required."

        if not content:
            return False, "Note content is required."

        # Verify subject belongs to user
        subject = next(
            (
                subject
                for subject in self.subject_manager.get_subjects(
                    user_email
                )
                if subject["id"] == subject_id
            ),
            None
        )

        if subject is None:
            return False, "Subject not found."

        # Verify topic belongs to subject/user
        topic = next(
            (
                topic
                for topic in self.topic_manager.get_topics(
                    subject_id,
                    user_email
                )
                if topic["id"] == topic_id
            ),
            None
        )

        if topic is None:
            return False, "Topic not found."

        notes = self.load_notes()

        new_note = {
            "id": str(uuid.uuid4()),
            "user_email": user_email,
            "type": "text",
            "subject_id": subject_id,
            "topic_id": topic_id,
            "title": title,
            "content": content,
            "image_path": "",
            "created_at": self._get_timestamp(),
            "updated_at": self._get_timestamp()
        }

        notes.append(new_note)
        self.save_notes(notes)

        self.activity_manager.add_activity(
            user_email,
            "Added note",
            "Note",
            title,
            f"Subject: {subject['name']} | Topic: {topic['name']}"
        )

        return True, "Note added successfully."

    # =========================================================
    # ADD IMAGE NOTE
    # =========================================================

    def add_image_note(
        self,
        user_email,
        subject_id,
        topic_id,
        title,
        image_path
    ):

        title = title.strip()

        if not title:
            return False, "Note title is required."

        if not image_path:
            return False, "Image is required."

        source = Path(image_path)

        if not source.exists():
            return False, "Image file not found."

        # Verify subject
        subject = next(
            (
                subject
                for subject in self.subject_manager.get_subjects(
                    user_email
                )
                if subject["id"] == subject_id
            ),
            None
        )

        if subject is None:
            return False, "Subject not found."

        # Verify topic
        topic = next(
            (
                topic
                for topic in self.topic_manager.get_topics(
                    subject_id,
                    user_email
                )
                if topic["id"] == topic_id
            ),
            None
        )

        if topic is None:
            return False, "Topic not found."

        notes = self.load_notes()

        note_id = str(uuid.uuid4())

        extension = source.suffix.lower()

        if not extension:
            extension = ".png"

        filename = f"{note_id}{extension}"

        destination = self.images_dir / filename

        try:
            shutil.copy2(
                source,
                destination
            )

        except Exception:
            return False, "Could not copy the image."

        new_note = {
            "id": note_id,
            "user_email": user_email,
            "type": "image",
            "subject_id": subject_id,
            "topic_id": topic_id,
            "title": title,
            "content": "",
            "image_path": str(destination),
            "created_at": self._get_timestamp(),
            "updated_at": self._get_timestamp()
        }

        notes.append(new_note)
        self.save_notes(notes)

        self.activity_manager.add_activity(
            user_email,
            "Added image note",
            "Note",
            title,
            f"Subject: {subject['name']} | Topic: {topic['name']}"
        )

        return True, "Image note added successfully."

    # =========================================================
    # GET ALL NOTES
    # =========================================================

    def get_notes(self, user_email):

        notes = self.load_notes()

        return [
            note
            for note in notes
            if note["user_email"] == user_email
        ]

    # =========================================================
    # GET SINGLE NOTE
    # =========================================================

    def get_note(
        self,
        note_id,
        user_email
    ):

        notes = self.get_notes(user_email)

        for note in notes:

            if note["id"] == note_id:
                return note

        return None

    # =========================================================
    # GET NOTES BY SUBJECT
    # =========================================================

    def get_notes_by_subject(
        self,
        subject_id,
        user_email
    ):

        notes = self.get_notes(user_email)

        return [
            note
            for note in notes
            if note["subject_id"] == subject_id
        ]

    # =========================================================
    # GET NOTES BY TOPIC
    # =========================================================

    def get_notes_by_topic(
        self,
        subject_id,
        topic_id,
        user_email
    ):

        notes = self.get_notes(user_email)

        return [
            note
            for note in notes
            if (
                note["subject_id"] == subject_id
                and note["topic_id"] == topic_id
            )
        ]

    # =========================================================
    # SEARCH
    # =========================================================

    def search_notes(
        self,
        user_email,
        query
    ):

        query = query.strip().lower()

        notes = self.get_notes(user_email)

        if not query:
            return notes

        results = []

        for note in notes:

            title = note.get(
                "title",
                ""
            ).lower()

            content = note.get(
                "content",
                ""
            ).lower()

            subject_name = self._get_subject_name(
                note["subject_id"],
                user_email
            ).lower()

            topic_name = self._get_topic_name(
                note["subject_id"],
                note["topic_id"],
                user_email
            ).lower()

            if (
                query in title
                or query in content
                or query in subject_name
                or query in topic_name
            ):
                results.append(note)

        return results

    # =========================================================
    # UPDATE TEXT NOTE
    # =========================================================

    def update_text_note(
        self,
        note_id,
        user_email,
        subject_id,
        topic_id,
        title,
        content
    ):

        title = title.strip()
        content = content.strip()

        if not title:
            return False, "Note title is required."

        if not content:
            return False, "Note content is required."

        notes = self.load_notes()

        for note in notes:

            if (
                note["id"] == note_id
                and note["user_email"] == user_email
            ):

                if note["type"] != "text":
                    return False, "This is not a text note."

                note["subject_id"] = subject_id
                note["topic_id"] = topic_id
                note["title"] = title
                note["content"] = content
                note["updated_at"] = self._get_timestamp()

                self.save_notes(notes)

                self.activity_manager.add_activity(
                    user_email,
                    "Updated note",
                    "Note",
                    title
                )

                return True, "Note updated successfully."

        return False, "Note not found."

    # =========================================================
    # UPDATE IMAGE NOTE DETAILS
    # =========================================================

    def update_image_note(
        self,
        note_id,
        user_email,
        subject_id,
        topic_id,
        title
    ):

        title = title.strip()

        if not title:
            return False, "Note title is required."

        notes = self.load_notes()

        for note in notes:

            if (
                note["id"] == note_id
                and note["user_email"] == user_email
            ):

                if note["type"] != "image":
                    return False, "This is not an image note."

                note["subject_id"] = subject_id
                note["topic_id"] = topic_id
                note["title"] = title
                note["updated_at"] = self._get_timestamp()

                self.save_notes(notes)

                self.activity_manager.add_activity(
                    user_email,
                    "Updated image note",
                    "Note",
                    title
                )

                return True, "Image note updated successfully."

        return False, "Note not found."

    # =========================================================
    # REPLACE IMAGE
    # =========================================================

    def replace_image(
        self,
        note_id,
        user_email,
        new_image_path
    ):

        source = Path(new_image_path)

        if not source.exists():
            return False, "New image file not found."

        notes = self.load_notes()

        for note in notes:

            if (
                note["id"] == note_id
                and note["user_email"] == user_email
            ):

                if note["type"] != "image":
                    return False, "This is not an image note."

                old_image = note.get(
                    "image_path",
                    ""
                )

                extension = source.suffix.lower()

                if not extension:
                    extension = ".png"

                destination = (
                    self.images_dir
                    / f"{note_id}{extension}"
                )

                # Delete old image
                if (
                    old_image
                    and Path(old_image).exists()
                    and Path(old_image).resolve()
                    != destination.resolve()
                ):

                    try:
                        Path(old_image).unlink()

                    except OSError:
                        pass

                try:
                    shutil.copy2(
                        source,
                        destination
                    )

                except Exception:
                    return False, "Could not replace the image."

                note["image_path"] = str(
                    destination
                )

                note["updated_at"] = (
                    self._get_timestamp()
                )

                self.save_notes(notes)

                self.activity_manager.add_activity(
                    user_email,
                    "Replaced note image",
                    "Note",
                    note["title"]
                )

                return True, "Image replaced successfully."

        return False, "Note not found."

    # =========================================================
    # DELETE NOTE
    # =========================================================

    def delete_note(
        self,
        note_id,
        user_email
    ):

        notes = self.load_notes()

        note_to_delete = next(
            (
                note
                for note in notes
                if (
                    note["id"] == note_id
                    and note["user_email"] == user_email
                )
            ),
            None
        )

        if note_to_delete is None:
            return False, "Note not found."

        # Delete image file if this is an image note
        image_path = note_to_delete.get(
            "image_path",
            ""
        )

        if image_path:

            image_file = Path(
                image_path
            )

            if image_file.exists():

                try:
                    image_file.unlink()

                except OSError:
                    pass

        updated_notes = [
            note
            for note in notes
            if not (
                note["id"] == note_id
                and note["user_email"] == user_email
            )
        ]

        self.save_notes(updated_notes)

        self.activity_manager.add_activity(
            user_email,
            "Deleted note",
            "Note",
            note_to_delete["title"]
        )

        return True, "Note deleted successfully."

    # =========================================================
    # NOTE COUNT
    # =========================================================

    def get_note_count(self, user_email):

        return len(
            self.get_notes(user_email)
        )