CREATE TABLE IF NOT EXISTS medication_reminders (
    id INTEGER PRIMARY KEY, medicationName TEXT NOT NULL, dosage TEXT NOT NULL,
    scheduledTime TEXT NOT NULL, frequency TEXT NOT NULL, isActive INTEGER NOT NULL,
    userId INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS medication_intake (
    id INTEGER PRIMARY KEY, reminderId INTEGER NOT NULL REFERENCES medication_reminders(id) ON DELETE CASCADE,
    intakeTime TEXT NOT NULL, isTaken INTEGER NOT NULL, comment TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS training_plans (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, goal TEXT NOT NULL, createdDate TEXT NOT NULL,
    isActive INTEGER NOT NULL, userId INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS training_sessions (
    id INTEGER PRIMARY KEY, planId INTEGER NOT NULL REFERENCES training_plans(id),
    sessionDate TEXT NOT NULL, duration INTEGER NOT NULL, trainingType TEXT NOT NULL,
    intensity REAL NOT NULL, caloriesBurned REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS nutrition_plans (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, dailyCalories INTEGER NOT NULL, createdDate TEXT NOT NULL,
    isActive INTEGER NOT NULL, userId INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS meals (
    id INTEGER PRIMARY KEY, planId INTEGER NOT NULL REFERENCES nutrition_plans(id), mealTime TEXT NOT NULL,
    foodName TEXT NOT NULL, calories INTEGER NOT NULL, protein REAL NOT NULL, fat REAL NOT NULL, carbs REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS friends (
    id INTEGER PRIMARY KEY, userId INTEGER NOT NULL REFERENCES users(id),
    friendId INTEGER NOT NULL REFERENCES users(id), friendshipStatus TEXT NOT NULL, addedDate TEXT NOT NULL,
    UNIQUE(userId, friendId), CHECK(userId != friendId)
);
CREATE TABLE IF NOT EXISTS challenges (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, challengeType TEXT NOT NULL,
    startDate TEXT NOT NULL, endDate TEXT NOT NULL, targetMetric TEXT NOT NULL, targetValue REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS participation (
    id INTEGER PRIMARY KEY, challengeId INTEGER NOT NULL REFERENCES challenges(id),
    userId INTEGER NOT NULL REFERENCES users(id), currentProgress REAL NOT NULL, status TEXT NOT NULL,
    UNIQUE(challengeId, userId)
);
CREATE TABLE IF NOT EXISTS achievements (
    userId INTEGER NOT NULL REFERENCES users(id), achievementId INTEGER NOT NULL, earnedDate TEXT NOT NULL,
    PRIMARY KEY(userId, achievementId)
);
CREATE TABLE IF NOT EXISTS scheduled_events (
    userId INTEGER NOT NULL REFERENCES users(id), eventKey TEXT NOT NULL, PRIMARY KEY(userId, eventKey)
);
CREATE TABLE IF NOT EXISTS recovery_codes (
    userId INTEGER PRIMARY KEY REFERENCES users(id), digest TEXT NOT NULL
);
