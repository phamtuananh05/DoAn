import factory

from catalog.models import Author, Book, BookAuthor, BookCategory, Category, Publisher


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Thể loại {n}")
    slug = factory.Sequence(lambda n: f"the-loai-{n}")


class AuthorFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Author

    name = factory.Sequence(lambda n: f"Tác giả {n}")


class PublisherFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Publisher

    name = factory.Sequence(lambda n: f"Nhà xuất bản {n}")


class BookFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Book
        skip_postgeneration_save = True

    title = factory.Sequence(lambda n: f"Sách {n}")
    slug = factory.Sequence(lambda n: f"sach-{n}")
    description = "Mô tả sách dùng cho kiểm thử."
    price = 86000
    stock = 10
    publisher = factory.SubFactory(PublisherFactory)

    @factory.post_generation
    def authors(obj, create, extracted, **kwargs):
        """BookFactory(authors=[a1, a2]) gắn tác giả cho sách."""
        if create and extracted:
            obj.authors.set(extracted)

    @factory.post_generation
    def categories(obj, create, extracted, **kwargs):
        """BookFactory(categories=[c1]) gắn thể loại cho sách."""
        if create and extracted:
            obj.categories.set(extracted)


class BookAuthorFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = BookAuthor

    book = factory.SubFactory(BookFactory)
    author = factory.SubFactory(AuthorFactory)


class BookCategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = BookCategory

    book = factory.SubFactory(BookFactory)
    category = factory.SubFactory(CategoryFactory)
