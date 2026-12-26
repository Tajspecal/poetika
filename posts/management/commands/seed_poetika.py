from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta

from accounts.models import Follow, Profile
from chat.models import Conversation, Message, Note
from interactions.models import Comment, PostBookmark, PostLike
from posts.models import Post


USERS = [
    ("my_name", "Вы", "", "Собираю любимые стихи, песни, цитаты и короткую прозу в «Поэтике».", 1),
    ("alina_poet", "Алина", "Ветрова", "Лирика больших городов, ночные трамваи и немного тишины.", 2),
    ("nort_sound", "Даня", "Норт", "Тексты песен, ночные куплеты и честный сторителлинг.", 3),
    ("madina_prose", "Мадина", "Сафарова", "Короткие рассказы, утренние наблюдения и цитаты из жизни.", 4),
    ("timur_verse", "Тимур", "Каримов", "Дорожные заметки, стихи о ветре и акустические баллады.", 5),
]

POSTS = [
    ("my_name", "Октябрьский чай", "poem", "", "Остывает на кухне корица,\nЗа окном шелестит листопад.\nХорошо, что умеем мы сбыться\nДаже там, где не ждут и молчат.", "осень уют лирика", "minimal", "cormorant", "left", 19),
    ("my_name", "Про тишину", "quote", "Из блокнота", "«Самые важные слова почти всегда звучат тихо — как снег, который падает ночью.»", "тишина ночь", "sakura", "marck", "center", 22),
    ("alina_poet", "Свеча на ветру", "poem", "", "Когда за окном затихают трамваи,\nИ город ложится в объятия сна,\nМы тихо друг друга в словах укрываем —\nТам, где не гаснет свеча у окна.", "ночь город лирика", "night", "playfair", "center", 19),
    ("alina_poet", "Письмо без адреса", "prose", "Отрывок", "Она складывала записки в старую шкатулку из-под чая. Не чтобы отправить — просто чтобы не забыть, каким светлым был тот ноябрь.", "осень тишина", "sunset", "lora", "left", 16),
    ("nort_sound", "Огни на проспекте", "song", "Новый альбом", "Ночной проспект рисует линии,\nМы ловим бит в пустых дворах.\nМой голос тонет в небе синем,\nСвобода дышит в этих строках.", "песня город ночь", "graphite", "playfair", "left", 18),
    ("nort_sound", "Северный ветер", "song", "Акустика", "Холодный ветер бьёт в стекло,\nНо я не сбавлю этот шаг.\nМне с этой музыкой светло,\nДаже когда вокруг бардак.", "песня дорога акустика", "emerald", "cormorant", "center", 20),
    ("madina_prose", "Запах свежего хлеба", "prose", "Зарисовка", "Из маленькой пекарни за углом тянуло тёплой корицей. Старик в сером пальто остановился и улыбнулся, словно вспомнил лето сорокалетней давности.", "утро город проза", "parchment", "lora", "left", 16),
    ("madina_prose", "Тихие слова", "quote", "Из дневника", "«Иногда одна честно сказанная фраза спасает лучше, чем сотни громких речей.»", "тишина утро мысли", "sakura", "marck", "center", 22),
    ("timur_verse", "Перекрёсток ветров", "poem", "", "За поворотом снова трасса,\nИ в небе гаснут фонари.\nПишу тебе на краешке атласа:\n«Храни свой свет и не гори».", "дорога лирика ночь", "night", "cormorant", "left", 19),
    ("timur_verse", "Утренний поезд", "song", "Черновик", "Вагон качается легко,\nСтучат колёса в унисон.\nУедем завтра далеко,\nГде тихий берег и рассвет.", "песня дорога утро", "sunset", "playfair", "center", 18),
]


class Command(BaseCommand):
    help = "Безопасно наполняет Poetika тестовыми данными из интерфейсных прототипов."

    def get_conversation(self, users):
        ids = {u.pk for u in users}
        for conversation in Conversation.objects.prefetch_related("participants"):
            if {u.pk for u in conversation.participants.all()} == ids:
                return conversation
        conversation = Conversation.objects.create()
        conversation.participants.add(*users)
        return conversation

    def handle(self, *args, **options):
        User = get_user_model()
        users = {}
        for username, first_name, last_name, bio, avatar_color in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first_name, "last_name": last_name},
            )
            changed = False
            if user.first_name != first_name:
                user.first_name = first_name
                changed = True
            if user.last_name != last_name:
                user.last_name = last_name
                changed = True
            if created:
                user.set_password("Poetika123!")
            if changed or created:
                user.save()
            Profile.objects.update_or_create(
                user=user,
                defaults={"bio": bio, "avatar_color": avatar_color},
            )
            users[username] = user

        for index, (username, title, post_type, source, text, tags, theme, font, align, font_size) in enumerate(POSTS):
            user = users[username]
            post, _ = Post.objects.get_or_create(
                author=user,
                title=title,
                defaults={
                    "post_type": post_type,
                    "source": source,
                    "text": text,
                    "tags": tags,
                    "theme": theme,
                    "font": font,
                    "align": align,
                    "font_size": font_size,
                    "author_display": f"{user.first_name} {user.last_name}".strip(),
                },
            )
            for field, value in {
                "post_type": post_type, "source": source, "text": text, "tags": tags,
                "theme": theme, "font": font, "align": align, "font_size": font_size,
                "author_display": f"{user.first_name} {user.last_name}".strip(),
            }.items():
                setattr(post, field, value)
            post.save()
            Post.objects.filter(pk=post.pk).update(created_at=timezone.now() - timedelta(days=min(index, 20)))

        for follower, following in [
            ("my_name", "alina_poet"), ("my_name", "nort_sound"),
            ("alina_poet", "nort_sound"), ("madina_prose", "alina_poet"),
        ]:
            Follow.objects.get_or_create(follower=users[follower], following=users[following])

        comments = [
            ("Свеча на ветру", "nort_sound", "Очень сильная последняя строка, прямо в настроение."),
            ("Свеча на ветру", "madina_prose", "Сохранила в закладки, чтобы перечитать вечером."),
            ("Огни на проспекте", "alina_poet", "Жду акустическую версию!"),
            ("Запах свежего хлеба", "my_name", "Будто сам там оказался, спасибо за тепло."),
            ("Тихие слова", "nort_sound", "В точку."),
            ("Октябрьский чай", "alina_poet", "Очень уютное стихотворение!"),
        ]
        for post_title, username, text in comments:
            post = Post.objects.filter(title=post_title).first()
            if post and not Comment.objects.filter(post=post, author=users[username], text=text).exists():
                Comment.objects.create(post=post, author=users[username], text=text)

        for post_title, username in [
            ("Свеча на ветру", "nort_sound"), ("Свеча на ветру", "madina_prose"),
            ("Огни на проспекте", "my_name"), ("Запах свежего хлеба", "alina_poet"),
        ]:
            post = Post.objects.filter(title=post_title).first()
            if post:
                PostLike.objects.get_or_create(post=post, user=users[username])
        for post_title, username in [
            ("Октябрьский чай", "my_name"), ("Свеча на ветру", "my_name"),
            ("Про тишину", "madina_prose"),
        ]:
            post = Post.objects.filter(title=post_title).first()
            if post:
                PostBookmark.objects.get_or_create(post=post, user=users[username])

        dialog_data = [
            ("alina_poet", ["Привет! Поделилась новым стихотворением — как тебе ритм?", "Очень нежно и атмосферно! Финал прямо в сердце.", "Спасибо огромное. Кстати, хочу записать голосовое прочтение."]),
            ("nort_sound", ["Даня, привет! Крутой вышел припев в «Северном ветре».", "Благодарю! Скоро выйдет акустическая версия — пришлю послушать."]),
            ("madina_prose", ["Доброе утро! Сохранила твою цитату про тишину в закладки.", "Мне очень приятно, Мадина!"]),
            ("timur_verse", ["Тимур, привет! Будешь на поэтическом вечере в субботу?", "Да, планирую прочитать пару новых дорожных заметок."]),
        ]
        for username, texts in dialog_data:
            conversation = self.get_conversation([users["my_name"], users[username]])
            for index, text in enumerate(texts):
                author = users["my_name"] if index % 2 == 0 else users[username]
                if not conversation.messages.filter(text=text).exists():
                    Message.objects.create(conversation=conversation, author=author, text=text)

        notes = [
            ("alina_poet", "Дописываю новый стих про ночной трамвай", "Свеча на ветру"),
            ("nort_sound", "Новый припев в акустике уже скоро!", "Северный ветер"),
            ("madina_prose", "Перечитываю ваши цитаты за утренним чаем", "Про тишину"),
            ("timur_verse", "Встречаемся в субботу на вечере чтений", None),
        ]
        for username, text, post_title in notes:
            post = Post.objects.filter(title=post_title).first() if post_title else None
            note, created = Note.objects.get_or_create(
                author=users[username],
                defaults={
                    "text": text,
                    "post": post,
                    "expires_at": timezone.now() + timedelta(days=1),
                },
            )
            if not created and note.expires_at <= timezone.now():
                note.text = text
                note.post = post
                note.expires_at = timezone.now() + timedelta(days=1)
                note.save(update_fields=["text", "post", "expires_at"])

        self.stdout.write(self.style.SUCCESS("Poetika: все тестовые данные перенесены в базу."))
