"""Serializer cho API quản trị mô hình gợi ý (03-api.md mục 10.3)."""

from rest_framework import serializers

from accounts.admin_serializers import UserBriefSerializer
from recommendations.models import ModelTrainingRun
from recommendations.training import MODEL_ALL

MODEL_TYPE_ERRORS = {
    "required": "Trường này là bắt buộc.",
    "null": "Trường này là bắt buộc.",
    "invalid_choice": "Loại mô hình không hợp lệ.",
}


class TrainingRunSerializer(serializers.ModelSerializer):
    triggered_by = UserBriefSerializer(allow_null=True)
    duration_seconds = serializers.SerializerMethodField()

    class Meta:
        model = ModelTrainingRun
        fields = [
            "id",
            "model_type",
            "status",
            "trigger",
            "triggered_by",
            "num_users",
            "num_books",
            "num_interactions",
            "metrics",
            "artifact_path",
            "error_message",
            "started_at",
            "finished_at",
            "duration_seconds",
        ]

    def get_duration_seconds(self, run) -> float | None:
        if run.finished_at is None:
            return None
        return round((run.finished_at - run.started_at).total_seconds(), 3)


class TrainingRunQuerySerializer(serializers.Serializer):
    model_type = serializers.ChoiceField(
        choices=ModelTrainingRun.ModelType.values,
        required=False,
        error_messages=MODEL_TYPE_ERRORS,
    )


class TrainRequestSerializer(serializers.Serializer):
    model_type = serializers.ChoiceField(
        choices=[MODEL_ALL, *ModelTrainingRun.ModelType.values],
        error_messages=MODEL_TYPE_ERRORS,
    )
