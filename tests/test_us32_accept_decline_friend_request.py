"""
US-32: Accept or Decline a Friend Request
Owner: Aryan Gupta

As a user, I want to accept or decline friend requests so that I control who
is connected with me.
"""

from extensions import db
from models import FriendRequest, User


def make_user(username):
    user = User(username=username)
    user.set_password("correct-horse-9")
    db.session.add(user)
    db.session.commit()
    return user


def send_request(sender, receiver, status="pending"):
    friend_request = FriendRequest(sender=sender, receiver=receiver, status=status)
    db.session.add(friend_request)
    db.session.commit()
    return friend_request


def log_in_as(client, user):
    with client.session_transaction() as session:
        session["user_id"] = user.id


def accept(client, request_id):
    return client.post(f"/friends/requests/{request_id}/accept")


def decline(client, request_id):
    return client.post(f"/friends/requests/{request_id}/decline")


def stored_status(request_id):
    return db.session.get(FriendRequest, request_id).status


def test_us32_accepting_a_pending_request_updates_its_status(client):
    """AC: Accepting a pending request changes its status to accepted."""
    neil, aryan = make_user("neil"), make_user("aryan")
    friend_request = send_request(neil, aryan)
    log_in_as(client, aryan)

    response = accept(client, friend_request.id)

    assert response.status_code == 200
    assert response.get_json()["status"] == "accepted"
    assert stored_status(friend_request.id) == "accepted"
    assert db.session.get(FriendRequest, friend_request.id).responded_at is not None


def test_us32_declining_a_pending_request_updates_its_status(client):
    """AC: Declining a pending request changes its status to declined."""
    neil, aryan = make_user("neil"), make_user("aryan")
    friend_request = send_request(neil, aryan)
    log_in_as(client, aryan)

    response = decline(client, friend_request.id)

    assert response.status_code == 200
    assert response.get_json()["status"] == "declined"
    assert stored_status(friend_request.id) == "declined"


def test_us32_accepting_connects_both_users(client):
    """DoD: Once accepted, both users see each other as friends."""
    neil, aryan = make_user("neil"), make_user("aryan")
    friend_request = send_request(neil, aryan)
    log_in_as(client, aryan)
    accept(client, friend_request.id)

    assert client.get("/friends").get_json()["friends"] == ["neil"]
    log_in_as(client, neil)
    assert client.get("/friends").get_json()["friends"] == ["aryan"]


def test_us32_declining_does_not_connect_the_users(client):
    neil, aryan = make_user("neil"), make_user("aryan")
    friend_request = send_request(neil, aryan)
    log_in_as(client, aryan)
    decline(client, friend_request.id)

    assert client.get("/friends").get_json() == {"count": 0, "friends": []}


def test_us32_pending_requests_are_listed_and_disappear_once_answered(client):
    """I can see the requests waiting for me, and answered ones leave the list."""
    neil, ayush, aryan = make_user("neil"), make_user("ayush"), make_user("aryan")
    from_neil = send_request(neil, aryan)
    send_request(ayush, aryan)
    log_in_as(client, aryan)

    before = client.get("/friends/requests").get_json()
    accept(client, from_neil.id)
    after = client.get("/friends/requests").get_json()

    assert sorted(request["from"] for request in before["requests"]) == ["ayush", "neil"]
    assert [request["from"] for request in after["requests"]] == ["ayush"]


def test_us32_only_the_receiver_can_answer_a_request(client):
    """I control my own connections: the sender or anyone else can't answer for me."""
    neil, ayush, aryan = make_user("neil"), make_user("ayush"), make_user("aryan")
    friend_request = send_request(neil, aryan)

    log_in_as(client, neil)
    assert accept(client, friend_request.id).status_code == 403
    log_in_as(client, ayush)
    assert decline(client, friend_request.id).status_code == 403
    assert stored_status(friend_request.id) == "pending"


def test_us32_an_answered_request_cannot_be_answered_again(client):
    """AC: Only a pending request can be accepted or declined."""
    neil, aryan = make_user("neil"), make_user("aryan")
    friend_request = send_request(neil, aryan)
    log_in_as(client, aryan)
    decline(client, friend_request.id)

    assert accept(client, friend_request.id).status_code == 409
    assert stored_status(friend_request.id) == "declined"


def test_us32_must_be_logged_in(client):
    neil, aryan = make_user("neil"), make_user("aryan")
    friend_request = send_request(neil, aryan)

    assert accept(client, friend_request.id).status_code == 401
    assert decline(client, friend_request.id).status_code == 401
    assert client.get("/friends/requests").status_code == 401
    assert stored_status(friend_request.id) == "pending"


def test_us32_missing_request_returns_404(client):
    log_in_as(client, make_user("aryan"))

    assert accept(client, 999).status_code == 404
    assert decline(client, 999).status_code == 404


def test_us32_works_after_logging_in_through_the_login_page(client):
    neil = make_user("neil")
    client.post("/register", data={"username": "aryan", "password": "correct-horse-9",
                                   "confirm_password": "correct-horse-9"})
    client.post("/login", data={"username": "aryan", "password": "correct-horse-9"})
    friend_request = send_request(neil, User.query.filter_by(username="aryan").one())

    assert accept(client, friend_request.id).status_code == 200
