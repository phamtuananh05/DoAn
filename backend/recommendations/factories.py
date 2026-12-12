import factory

from recommendations.models import ModelTrainingRun


class ModelTrainingRunFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ModelTrainingRun

    model_type = ModelTrainingRun.ModelType.TFIDF
    status = ModelTrainingRun.Status.RUNNING
    trigger = ModelTrainingRun.Trigger.MANUAL
