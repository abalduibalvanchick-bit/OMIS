from dataclasses import dataclass
from datetime import datetime, time


@dataclass
class MedicationReminder:
    id: int
    medicationName: str
    dosage: str
    scheduledTime: time
    frequency: str
    isActive: bool
    userId: int


@dataclass
class MedicationIntake:
    id: int
    reminderId: int
    intakeTime: datetime
    isTaken: bool
    comment: str


@dataclass
class TrainingPlan:
    id: int
    name: str
    goal: str
    createdDate: datetime
    isActive: bool
    userId: int


@dataclass
class TrainingSession:
    id: int
    planId: int
    sessionDate: datetime
    duration: int
    trainingType: str
    intensity: float
    caloriesBurned: float


@dataclass
class NutritionPlan:
    id: int
    name: str
    dailyCalories: int
    createdDate: datetime
    isActive: bool
    userId: int


@dataclass
class MealEntry:
    id: int
    planId: int
    mealTime: datetime
    foodName: str
    calories: int
    protein: float
    fat: float
    carbs: float


@dataclass
class Friend:
    id: int
    userId: int
    friendId: int
    friendshipStatus: str
    addedDate: datetime


@dataclass
class Challenge:
    id: int
    name: str
    description: str
    challengeType: str
    startDate: datetime
    endDate: datetime
    targetMetric: str
    targetValue: float


@dataclass
class ChallengeParticipation:
    id: int
    challengeId: int
    userId: int
    currentProgress: float
    status: str
    rank: int


@dataclass
class Achievement:
    id: int
    name: str
    description: str
    icon: str
    condition: str
    earnedDate: datetime | None
    userId: int
