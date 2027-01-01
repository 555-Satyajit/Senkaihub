import factory

from apps.posts.models import Post, PostCategory
from apps.users.tests.factories import UserFactory


class PostCategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PostCategory

    name = factory.Sequence(lambda n: f"Category {n}")
    slug = factory.Sequence(lambda n: f"category-{n}")


class PostFactory(factory.django.DjangoModelFactory):
    """A public text post outside any clan."""

    class Meta:
        model = Post

    author = factory.SubFactory(UserFactory)
    category = factory.SubFactory(PostCategoryFactory)
    title = factory.Sequence(lambda n: f"Post {n}")
