from datetime import datetime

from extension_models import Friend

from .data import _read_rows


class SocialService:
    def __init__(self, dataManager, userId):
        self.friends = []
        self._db = dataManager._db
        self._userId = userId

    def addFriend(self, userId: int, friendId: int) -> bool:
        if userId != self._userId or userId == friendId or not self._db.execute(
            "SELECT 1 FROM users WHERE id=?", (friendId,),
        ).fetchone():
            return False
        with self._db:
            cursor = self._db.execute(
                """INSERT INTO friends(userId,friendId,friendshipStatus,addedDate)
                   SELECT ?,?,'pending',? WHERE NOT EXISTS(
                       SELECT 1 FROM friends WHERE (userId=? AND friendId=?) OR (userId=? AND friendId=?))""",
                (userId, friendId, datetime.now().isoformat(), userId, friendId, friendId, userId),
            )
        return bool(cursor.rowcount)

    def removeFriend(self, userId: int, friendId: int) -> None:
        with self._db:
            self._db.execute("DELETE FROM friends WHERE (userId=? AND friendId=?) OR (userId=? AND friendId=?)",
                             (userId, friendId, friendId, userId))

    def getFriends(self, userId: int) -> list:
        self.friends = _read_rows(
            self._db, "SELECT * FROM friends WHERE userId=? OR friendId=? ORDER BY id DESC", (userId, userId),
            Friend, addedDate=datetime.fromisoformat,
        )
        return self.friends.copy()

    def acceptFriendRequest(self, requestId: int) -> None:
        with self._db:
            self._db.execute("UPDATE friends SET friendshipStatus='accepted' WHERE id=? AND friendId=? AND friendshipStatus='pending'",
                             (requestId, self._userId))

    def rejectFriendRequest(self, requestId: int) -> None:
        with self._db:
            self._db.execute("DELETE FROM friends WHERE id=? AND friendId=? AND friendshipStatus='pending'",
                             (requestId, self._userId))


def find_user_by_email(socialService, email):
    row = socialService._db.execute("SELECT id FROM users WHERE email=?", (email.strip(),)).fetchone()
    return row["id"] if row is not None else None
