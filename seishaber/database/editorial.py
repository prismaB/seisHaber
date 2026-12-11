"""Persistent editorial operations; original article rows are never deleted."""

from datetime import timezone

from sqlalchemy import delete, func, insert, select, update

from seishaber.services.grouping import similarity
from .models import ArticleGroupModel, EditorNoteModel, GroupArticleModel, RawRecordModel, SourceSettingModel

STATUSES = {"NEW", "IN_REVIEW", "APPROVED", "REJECTED", "ARCHIVED"}
CATEGORIES = {"Yapay Zekâ", "Yazılım", "Donanım", "Siber Güvenlik", "Açık Kaynak", "Bilim", "Teknoloji", "Girişimcilik"}


def _utc(value):
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


class EditorialRepository:
    def __init__(self, engine):
        self.engine = engine

    def update_article(self, article_id, *, status=None, category=None, tags=None, fields=None):
        values = {}
        if fields is None or "editorial_status" in fields: values["editorial_status"] = status
        if fields is None or "editorial_category" in fields: values["editorial_category"] = category
        if fields is None or "editorial_tags" in fields: values["editorial_tags"] = tags
        with self.engine.begin() as connection:
            result = connection.execute(update(RawRecordModel).where(RawRecordModel.id == article_id).values(**values))
            return result.rowcount == 1

    def bulk_status(self, ids, status):
        with self.engine.begin() as connection:
            existing = connection.execute(select(RawRecordModel.id).where(RawRecordModel.id.in_(ids))).scalars().all()
            if len(existing) != len(set(ids)):
                raise ValueError("One or more articles do not exist")
            connection.execute(update(RawRecordModel).where(RawRecordModel.id.in_(ids)).values(editorial_status=status))
            return len(existing)

    def notes(self, article_id):
        with self.engine.connect() as connection:
            rows = connection.execute(select(EditorNoteModel.__table__).where(EditorNoteModel.article_id == article_id)
                                      .order_by(EditorNoteModel.id)).mappings().all()
        return [{**dict(row), "created_at": _utc(row.created_at), "updated_at": _utc(row.updated_at)} for row in rows]

    def create_note(self, article_id, body):
        with self.engine.begin() as connection:
            if connection.execute(select(RawRecordModel.id).where(RawRecordModel.id == article_id)).scalar_one_or_none() is None:
                return None
            result = connection.execute(insert(EditorNoteModel).values(article_id=article_id, body=body))
            note_id = int(result.inserted_primary_key[0])
        return next(note for note in self.notes(article_id) if note["id"] == note_id)

    def update_note(self, note_id, body):
        with self.engine.begin() as connection:
            row = connection.execute(select(EditorNoteModel.article_id).where(EditorNoteModel.id == note_id)).scalar_one_or_none()
            if row is None: return None
            connection.execute(update(EditorNoteModel).where(EditorNoteModel.id == note_id)
                               .values(body=body, updated_at=func.current_timestamp()))
        return next(note for note in self.notes(row) if note["id"] == note_id)

    def delete_note(self, note_id):
        with self.engine.begin() as connection:
            return connection.execute(delete(EditorNoteModel).where(EditorNoteModel.id == note_id)).rowcount == 1

    def recent_articles(self, limit=200):
        with self.engine.connect() as connection:
            rows = connection.execute(select(RawRecordModel.id, RawRecordModel.source_id,
                RawRecordModel.title, RawRecordModel.published_at)
                .join(SourceSettingModel, SourceSettingModel.source_id == RawRecordModel.source_id)
                .where(SourceSettingModel.enabled.is_(True))
                .order_by(RawRecordModel.id.desc()).limit(limit)).mappings()
            return [dict(row) for row in rows]

    def refresh_suggestions(self, limit=200):
        articles = self.recent_articles(limit)
        with self.engine.connect() as connection:
            confirmed = set(connection.execute(select(GroupArticleModel.article_id)
                .join(ArticleGroupModel, ArticleGroupModel.id == GroupArticleModel.group_id)
                .where(ArticleGroupModel.status == "CONFIRMED")).scalars())
        articles = [article for article in articles if article["id"] not in confirmed]
        candidates = []
        for index, left in enumerate(articles):
            for right in articles[index + 1:]:
                score = similarity(left, right)
                if score:
                    candidates.append((score, left["id"], right["id"]))
        candidates.sort(reverse=True)
        created = 0
        with self.engine.begin() as connection:
            for score, left, right in candidates[:100]:
                key = f"{min(left, right)}:{max(left, right)}"
                if connection.execute(select(ArticleGroupModel.id).where(ArticleGroupModel.pair_key == key)).scalar_one_or_none():
                    continue
                result = connection.execute(insert(ArticleGroupModel).values(status="SUGGESTED", pair_key=key))
                group_id = int(result.inserted_primary_key[0])
                connection.execute(insert(GroupArticleModel), [{"group_id": group_id, "article_id": left},
                                                            {"group_id": group_id, "article_id": right}])
                created += 1
        return {"candidates": len(candidates), "created": created}

    def groups(self, status=None, limit=100):
        statement = select(ArticleGroupModel.__table__).order_by(ArticleGroupModel.id.desc()).limit(limit)
        if status: statement = statement.where(ArticleGroupModel.status == status)
        with self.engine.connect() as connection:
            groups = connection.execute(statement).mappings().all()
            result = []
            for group in groups:
                members = connection.execute(select(RawRecordModel.id, RawRecordModel.source_id,
                    RawRecordModel.title).join(GroupArticleModel, GroupArticleModel.article_id == RawRecordModel.id)
                    .where(GroupArticleModel.group_id == group.id).order_by(RawRecordModel.id)).mappings().all()
                result.append({"id": group.id, "status": group.status, "primary_article_id": group.primary_article_id,
                               "created_at": _utc(group.created_at), "updated_at": _utc(group.updated_at),
                               "articles": [dict(row) for row in members]})
            return result

    def group(self, group_id):
        with self.engine.connect() as connection:
            row = connection.execute(select(ArticleGroupModel.__table__)
                .where(ArticleGroupModel.id == group_id)).mappings().one_or_none()
            if row is None: return None
            members = connection.execute(select(RawRecordModel.id, RawRecordModel.source_id,
                RawRecordModel.title).join(GroupArticleModel, GroupArticleModel.article_id == RawRecordModel.id)
                .where(GroupArticleModel.group_id == group_id).order_by(RawRecordModel.id)).mappings().all()
            return {"id": row.id, "status": row.status, "primary_article_id": row.primary_article_id,
                    "created_at": _utc(row.created_at), "updated_at": _utc(row.updated_at),
                    "articles": [dict(member) for member in members]}

    def _already_confirmed(self, connection, ids, exclude=None):
        statement = (select(GroupArticleModel.article_id).join(ArticleGroupModel,
                     ArticleGroupModel.id == GroupArticleModel.group_id)
                     .where(GroupArticleModel.article_id.in_(ids), ArticleGroupModel.status == "CONFIRMED"))
        if exclude: statement = statement.where(GroupArticleModel.group_id != exclude)
        return connection.execute(statement).first() is not None

    def create_group(self, ids, primary):
        with self.engine.begin() as connection:
            found = connection.execute(select(RawRecordModel.id).where(RawRecordModel.id.in_(ids))).scalars().all()
            if len(found) != len(set(ids)) or self._already_confirmed(connection, ids):
                raise ValueError("Article missing or already in a confirmed group")
            result = connection.execute(insert(ArticleGroupModel).values(status="CONFIRMED", primary_article_id=primary))
            group_id = int(result.inserted_primary_key[0])
            connection.execute(insert(GroupArticleModel), [{"group_id": group_id, "article_id": aid} for aid in ids])
        return self.group(group_id)

    def decide_group(self, group_id, decision, primary=None):
        with self.engine.begin() as connection:
            status = connection.execute(select(ArticleGroupModel.status).where(ArticleGroupModel.id == group_id)).scalar_one_or_none()
            if status != "SUGGESTED": return None
            ids = connection.execute(select(GroupArticleModel.article_id).where(GroupArticleModel.group_id == group_id)).scalars().all()
            if decision == "CONFIRMED":
                if primary not in ids or self._already_confirmed(connection, ids):
                    raise ValueError("Invalid primary or article already grouped")
            connection.execute(update(ArticleGroupModel).where(ArticleGroupModel.id == group_id)
                               .values(status=decision, primary_article_id=primary if decision == "CONFIRMED" else None,
                                       updated_at=func.current_timestamp()))
        return self.group(group_id)

    def add_member(self, group_id, article_id):
        with self.engine.begin() as connection:
            status = connection.execute(select(ArticleGroupModel.status).where(ArticleGroupModel.id == group_id)).scalar_one_or_none()
            if status != "CONFIRMED": raise ValueError("Confirmed group not found")
            if connection.execute(select(RawRecordModel.id).where(RawRecordModel.id == article_id)).scalar_one_or_none() is None:
                raise ValueError("Article not found")
            if self._already_confirmed(connection, [article_id]): raise ValueError("Article already grouped")
            connection.execute(insert(GroupArticleModel).values(group_id=group_id, article_id=article_id))
        return self.group(group_id)

    def remove_member(self, group_id, article_id):
        with self.engine.begin() as connection:
            result = connection.execute(delete(GroupArticleModel).where(GroupArticleModel.group_id == group_id,
                                                                        GroupArticleModel.article_id == article_id))
            if result.rowcount != 1: return None
            connection.execute(update(ArticleGroupModel).where(ArticleGroupModel.id == group_id,
                         ArticleGroupModel.primary_article_id == article_id)
                         .values(primary_article_id=None, updated_at=func.current_timestamp()))
        return self.group(group_id)

    def set_primary(self, group_id, article_id):
        with self.engine.begin() as connection:
            group = connection.execute(select(ArticleGroupModel.status).where(ArticleGroupModel.id == group_id)).scalar_one_or_none()
            member = connection.execute(select(GroupArticleModel.article_id).where(GroupArticleModel.group_id == group_id,
                                                                                   GroupArticleModel.article_id == article_id)).first()
            if group != "CONFIRMED" or not member: return None
            connection.execute(update(ArticleGroupModel).where(ArticleGroupModel.id == group_id)
                               .values(primary_article_id=article_id, updated_at=func.current_timestamp()))
        return self.group(group_id)
