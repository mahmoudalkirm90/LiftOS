from rest_framework.throttling import UserRateThrottle


class TrainerWriteRateThrottle(UserRateThrottle):
    scope = "trainer_write"

class TraineeExerciseLogRateThrottle(UserRateThrottle):
    scope = "trainee_log_write" 