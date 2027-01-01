from django.core.management.base import BaseCommand

from apps.wars.models import WarTheme

# They name no real person, and nothing about politics or religion.
THEMES = [
    ("Rooftops After Rain", "Wet tiles, neon puddles and somebody up where they shouldn't be."),
    ("The Last Train Home", "An empty carriage, a long night, and one passenger who isn't tired."),
    ("Rival's Smile", "The moment before the fight when both of them are enjoying it."),
    ("Spirit of the Season", "Give spring, summer, autumn or winter a face of its own."),
    ("Kitchen Battle", "Cooking, drawn like the final episode of a fighting series."),
    ("Forgotten Machine", "A robot that has stood still long enough for the plants to move in."),
    ("Festival Night", "Lanterns, masks, food stalls and one thing that doesn't belong."),
    ("Transformation", "The single frame in the middle, when they are neither one nor the other."),
    ("City in the Clouds", "A place to live that has no ground beneath it."),
    ("Unlikely Partners", "Two characters who should never have ended up on the same side."),
    ("Blade and Blossom", "Something sharp and something gentle in the same picture."),
    ("Under the Sea", "A kingdom, a monster or a quiet morning, far below the waves."),
    ("The Day Magic Broke", "Every spell stopped working at noon."),
    ("Familiar", "The small companion that is clearly the one in charge."),
    ("First Day at the Guild", "New boots, a shaking hand and a board full of quests."),
    ("Echoes of a Hero", "What is left behind long after the story ended."),
]


class Command(BaseCommand):
    help = "Add the starting themes for clan wars. Existing ones are left as they are."

    def handle(self, *args: object, **options: object) -> None:
        created = [
            WarTheme.objects.get_or_create(title=title, defaults={"description": description})[1]
            for title, description in THEMES
        ]
        self.stdout.write(self.style.SUCCESS(f"Seeded war themes ({sum(created)} created)."))
