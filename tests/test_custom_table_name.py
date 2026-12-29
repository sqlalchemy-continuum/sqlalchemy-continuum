import sqlalchemy as sa

from sqlalchemy_continuum import versioning_manager
from sqlalchemy_continuum.utils import version_table
from tests import TestCase


class CustomTableNameTestCase(TestCase):
    @property
    def options(self):
        return {**super().options, 'table_name': '%s_history'}

    def teardown_method(self, method):
        super().teardown_method(method)
        # make_versioned() updates the global manager's options in place
        versioning_manager.options['table_name'] = '%s_version'


class TestCustomVersionTableName(CustomTableNameTestCase):
    def create_models(self):
        class Article(self.Model):
            __tablename__ = 'article'
            __versioned__ = {}

            id = sa.Column(sa.Integer, autoincrement=True, primary_key=True)
            name = sa.Column(sa.Unicode(255))

        article_tag = sa.Table(
            'article_tag',
            self.Model.metadata,
            sa.Column(
                'article_id',
                sa.Integer,
                sa.ForeignKey('article.id'),
                primary_key=True,
            ),
            sa.Column('tag_id', sa.Integer, sa.ForeignKey('tag.id'), primary_key=True),
        )

        class Tag(self.Model):
            __tablename__ = 'tag'
            __versioned__ = {}

            id = sa.Column(sa.Integer, autoincrement=True, primary_key=True)
            name = sa.Column(sa.Unicode(255))

        class Comment(self.Model):
            __tablename__ = 'comment'
            __versioned__ = {}

            id = sa.Column(sa.Integer, autoincrement=True, primary_key=True)
            content = sa.Column(sa.Unicode(255))
            article_id = sa.Column(sa.Integer, sa.ForeignKey(Article.id))
            article = sa.orm.relationship(Article, backref='comments')

        Tag.articles = sa.orm.relationship(
            Article, secondary=article_tag, backref='tags'
        )

        self.Article = Article
        self.Tag = Tag
        self.Comment = Comment
        self.article_tag = article_tag

    def test_version_table_with_table_name_format(self):
        assert 'article_version' not in self.Model.metadata.tables
        assert (
            version_table(self.Article.__table__, '%s_history')
            is self.Model.metadata.tables['article_history']
        )
        assert (
            version_table(self.article_tag, '%s_history')
            is self.Model.metadata.tables['article_tag_history']
        )

    def test_one_to_many_relationships(self):
        article = self.Article(name='Some article')
        article.comments.append(self.Comment(content='Some comment'))
        self.session.add(article)
        self.session.commit()

        assert len(article.versions[0].comments) == 1
        comment_version = article.comments[0].versions[0]
        assert comment_version.article == article.versions[0]

    def test_many_to_many_relationships(self):
        article = self.Article(name='Some article')
        article.tags.append(self.Tag(name='some tag'))
        self.session.add(article)
        self.session.commit()

        assert len(article.versions[0].tags) == 1
        assert article.tags[0].versions[0].articles == [article.versions[0]]


class TestCustomVersionTableNameWithJoinedInheritance(CustomTableNameTestCase):
    def create_models(self):
        class TextItem(self.Model):
            __tablename__ = 'text_item'
            __versioned__ = {}

            id = sa.Column(sa.Integer, autoincrement=True, primary_key=True)
            type = sa.Column(sa.Unicode(255))
            __mapper_args__ = {'polymorphic_on': type}

        class Article(TextItem):
            __tablename__ = 'article'
            __mapper_args__ = {'polymorphic_identity': 'article'}

            id = sa.Column(sa.Integer, sa.ForeignKey(TextItem.id), primary_key=True)
            name = sa.Column(sa.Unicode(255))

        self.TextItem = TextItem
        self.Article = Article

    def test_insert(self):
        article = self.Article(name='Some article')
        self.session.add(article)
        self.session.commit()

        version = article.versions[0]
        assert version.name == 'Some article'
        assert 'text_item_history' in self.Model.metadata.tables
        assert 'article_history' in self.Model.metadata.tables
