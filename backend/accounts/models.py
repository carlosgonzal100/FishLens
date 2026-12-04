from django.db import models


class Account(models.Model):
    """A registered user, saved in the "accounts" collection."""

    first_name = models.CharField(max_length=20)
    last_name = models.CharField(max_length=20)
    email = models.EmailField(unique=True)  # saved in lowercase
    username = models.CharField(max_length=16, unique=True)  # saved in lowercase
    password = models.CharField(max_length=128)  # a salted hash, never the real password
    # User Story 2.2: a small JPEG saved as a data URL ("data:image/jpeg;base64,...").
    # Empty when the user hasn't set a picture.
    profile_picture = models.TextField(blank=True, default="")
    # User Story 3.2: a private account approves each new follower.
    is_private = models.BooleanField(default=False)

    class Meta:
        db_table = "accounts"

    def __str__(self):
        return self.username


class Follow(models.Model):
    """One user following another, saved in the "follows" collection (User Stories 3.1 and 3.2).

    Following a public account is accepted right away. Following a private account
    starts as a request, which that account's owner approves or declines.
    """

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        ACCEPTED = "accepted", "Accepted"

    follower = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="following_links")
    following = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="follower_links")
    # Follows saved before User Story 3.2 were all accepted.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACCEPTED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "follows"
        # Someone can follow (or ask to follow) the same account only once.
        constraints = [
            models.UniqueConstraint(fields=["follower", "following"], name="unique_follow"),
        ]

    def __str__(self):
        return f"{self.follower} -> {self.following} ({self.status})"
