"""API quản trị mô hình gợi ý (03-api.md mục 10.3, UC25). Logic nằm trong training.py."""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ADMIN_PERMISSIONS
from config.exceptions import ApiError
from recommendations import training
from recommendations.admin_serializers import (
    TrainingRunQuerySerializer,
    TrainingRunSerializer,
    TrainRequestSerializer,
)


def _run_data(run):
    return TrainingRunSerializer(run).data if run else None


class RecommenderStatusView(APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        result = training.recommender_status()
        models = {
            model_type: {
                "current": _run_data(info["current"]),
                "latest": _run_data(info["latest"]),
                "is_running": info["is_running"],
            }
            for model_type, info in result["models"].items()
        }
        return Response({**result, "models": models})


class TrainingRunListView(ListAPIView):
    permission_classes = ADMIN_PERMISSIONS
    serializer_class = TrainingRunSerializer

    def get_queryset(self):
        params = TrainingRunQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return training.training_runs(params.validated_data.get("model_type"))


class TrainView(APIView):
    """POST {model_type: all|tfidf|svd}: 202 {run_ids}; đang chạy thì 409 TRAINING_RUNNING."""

    permission_classes = ADMIN_PERMISSIONS

    def post(self, request):
        serializer = TrainRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            run_ids = training.start_manual_training(
                serializer.validated_data["model_type"], request.user
            )
        except training.TrainingRunningError as exc:
            raise ApiError(
                "TRAINING_RUNNING",
                message=str(exc),
                details={"model_types": exc.model_types},
                status_code=status.HTTP_409_CONFLICT,
            ) from exc
        except Exception as exc:
            raise ApiError(
                "INTERNAL_ERROR",
                message="Không gửi được tác vụ huấn luyện, vui lòng thử lại sau.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc
        return Response({"run_ids": run_ids}, status=status.HTTP_202_ACCEPTED)
