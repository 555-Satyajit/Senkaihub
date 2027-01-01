import factory

from apps.tracker.models import Series, SeriesExternalId, UserProgress


class SeriesFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Series

    title = factory.Sequence(lambda n: f"Series {n}")
    kind = "anime"


def add_mal_id(series: Series, *numbers: int) -> Series:
    for number in numbers:
        SeriesExternalId.objects.create(
            series=series, kind=series.kind, provider="mal", external_id=str(number)
        )
    return series


def watched(user, series: Series, unit: int) -> UserProgress:
    """Put the user's progress at `unit`, whatever it was."""
    progress, _ = UserProgress.objects.update_or_create(
        user=user, series=series, defaults={"unit": unit}
    )
    return progress
