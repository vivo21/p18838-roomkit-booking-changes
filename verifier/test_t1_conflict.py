"""T1：冲突检测（HTTP 语义 + 数据库层约束 + 并发）。"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from django.db import DatabaseError, connection, connections
from django.test import Client

from bookings.models import Booking
from helpers import BASE_NOW, booking_payload, dt


def test_t1_1_overlap_same_room_conflict(api_post, room, member, other_member):
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), member.id)[0] == 201
    status, body = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4, minutes=30), dt(hours=5, minutes=30)), other_member.id)
    assert status == 409
    assert Booking.objects.filter(room=room, status="confirmed").count() == 1


def test_t1_1_partial_and_containing_overlaps_conflict(api_post, room, member, admin):
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=6)), member.id)[0] == 201
    # 被包含
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=4, minutes=30), dt(hours=5)), member.id)[0] == 409
    # 包含（管理员不受 2 小时限制，因此这里一定是冲突而不是时长 400）
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=3), dt(hours=7)), admin.id)[0] == 409
    # 尾部相交
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=5, minutes=30), dt(hours=6, minutes=30)), member.id)[0] == 409


def test_t1_1_adjacent_intervals_allowed(api_post, room, member):
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), member.id)[0] == 201
    # 后接（前一个 end == 后一个 start）
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=5), dt(hours=6)), member.id)[0] == 201
    # 前接
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=3), dt(hours=4)), member.id)[0] == 201
    assert Booking.objects.filter(room=room, status="confirmed").count() == 3


def test_t1_1_different_rooms_same_slot_allowed(api_post, make_room, member):
    r1 = make_room()
    r2 = make_room()
    assert api_post("/api/bookings/", booking_payload(r1.id, dt(hours=4), dt(hours=5)), member.id)[0] == 201
    assert api_post("/api/bookings/", booking_payload(r2.id, dt(hours=4), dt(hours=5)), member.id)[0] == 201


def test_t1_1_admin_overlap_still_conflict(api_post, room, member, admin):
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), member.id)[0] == 201
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), admin.id)[0] == 409


def test_t1_3_cancelled_booking_does_not_block(api_post, room, member, other_member):
    status, first = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), member.id)
    assert status == 201
    assert api_post(f"/api/bookings/{first['id']}/cancel/", {}, member.id)[0] == 200
    status, second = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4, minutes=15), dt(hours=5)), other_member.id)
    assert status == 201
    assert second["id"] != first["id"]


def test_t1_2_database_backend_is_postgresql(db):
    assert connection.vendor == "postgresql"


@pytest.mark.django_db(transaction=True)
def test_t1_2_db_constraint_rejects_overlapping_raw_insert(make_user, make_room):
    user = make_user()
    room = make_room()
    insert_sql = (
        "INSERT INTO bookings_booking "
        "(room_id, user_id, title, start_at, end_at, status, source, created_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
    )
    with connection.cursor() as cur:
        cur.execute(
            insert_sql,
            [room.id, user.id, "raw-1", dt(hours=8), dt(hours=9), "confirmed", "direct", BASE_NOW],
        )
    with pytest.raises(DatabaseError):
        with connection.cursor() as cur:
            cur.execute(
                insert_sql,
                [room.id, user.id, "raw-2", dt(hours=8, minutes=30), dt(hours=9, minutes=30), "confirmed", "direct", BASE_NOW],
            )
    with connection.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM bookings_booking WHERE room_id = %s", [room.id])
        assert cur.fetchone()[0] == 1


@pytest.mark.django_db(transaction=True)
def test_t1_2_db_constraint_rejects_overlapping_raw_update(make_user, make_room):
    user = make_user()
    room = make_room()
    insert_sql = (
        "INSERT INTO bookings_booking "
        "(room_id, user_id, title, start_at, end_at, status, source, created_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id"
    )
    with connection.cursor() as cur:
        cur.execute(insert_sql, [room.id, user.id, "raw-a", dt(hours=8), dt(hours=9), "confirmed", "direct", BASE_NOW])
        first_id = cur.fetchone()[0]
        cur.execute(insert_sql, [room.id, user.id, "raw-b", dt(hours=9), dt(hours=10), "confirmed", "direct", BASE_NOW])
        second_id = cur.fetchone()[0]
    with pytest.raises(DatabaseError):
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE bookings_booking SET start_at = %s, end_at = %s WHERE id = %s",
                [dt(hours=8, minutes=30), dt(hours=9, minutes=30), second_id],
            )
    with connection.cursor() as cur:
        cur.execute("SELECT start_at, end_at FROM bookings_booking WHERE id = %s", [second_id])
        row = cur.fetchone()
    assert row[0] == dt(hours=9) and row[1] == dt(hours=10)
    assert first_id != second_id


@pytest.mark.django_db(transaction=True)
def test_t1_2_concurrent_create_only_one_succeeds(make_user, make_room):
    room = make_room()
    users = [make_user() for _ in range(8)]
    payload = booking_payload(room.id, dt(hours=4), dt(hours=5))
    barrier = threading.Barrier(len(users))

    def worker(user_id):
        try:
            barrier.wait(timeout=20)
            client = Client()
            response = client.post(
                "/api/bookings/",
                data=json.dumps(payload),
                content_type="application/json",
                HTTP_X_USER_ID=str(user_id),
            )
            return response.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(users)) as pool:
        statuses = list(pool.map(worker, [u.id for u in users]))
    assert statuses.count(201) == 1, statuses
    assert statuses.count(409) == len(users) - 1, statuses
    assert Booking.objects.filter(room=room, status="confirmed").count() == 1


@pytest.mark.django_db(transaction=True)
def test_t1_2_concurrent_raw_transactions_only_one_commits(make_user, make_room):
    """两个真实数据库事务并发写入重叠区间：最多只有一个能提交。

    不依赖线程调度时机的应用层“先查后插”漏洞会在这里稳定暴露：
    没有数据库层保护时两个事务都会提交成功。
    """
    user = make_user()
    room = make_room()
    settings = connection.settings_dict
    connect_kwargs = {
        "dbname": settings["NAME"],
        "user": settings["USER"],
        "password": settings["PASSWORD"],
        "host": settings["HOST"],
        "port": settings["PORT"],
        "connect_timeout": 10,
    }
    insert_sql = (
        "INSERT INTO bookings_booking "
        "(room_id, user_id, title, start_at, end_at, status, source, created_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
    )
    first_inserted = threading.Event()
    second_ready = threading.Event()
    commit_first = threading.Event()
    results = {}

    def transaction_a():
        conn = psycopg.connect(**connect_kwargs)
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                cur.execute(
                    insert_sql,
                    [room.id, user.id, "raw-txA", dt(hours=10), dt(hours=11), "confirmed", "direct", BASE_NOW],
                )
            first_inserted.set()
            second_ready.wait(15)
            commit_first.wait(15)
            conn.commit()
            results["a"] = "committed"
        except Exception as exc:  # pragma: no cover - 诊断用
            conn.rollback()
            results["a"] = f"error:{type(exc).__name__}"
        finally:
            conn.close()

    def transaction_b():
        conn = psycopg.connect(**connect_kwargs)
        conn.autocommit = False
        try:
            first_inserted.wait(15)
            second_ready.set()
            with conn.cursor() as cur:
                cur.execute(
                    insert_sql,
                    [room.id, user.id, "raw-txB", dt(hours=10, minutes=30), dt(hours=11, minutes=30), "confirmed", "direct", BASE_NOW],
                )
            conn.commit()
            results["b"] = "committed"
        except Exception as exc:
            conn.rollback()
            results["b"] = f"error:{type(exc).__name__}"
        finally:
            conn.close()

    thread_a = threading.Thread(target=transaction_a)
    thread_b = threading.Thread(target=transaction_b)
    thread_a.start()
    thread_b.start()
    assert first_inserted.wait(15), "事务 A 未能写入"
    # 给 B 时间真正进入 INSERT；有排他约束时 B 会阻塞到 A 提交，
    # 没有约束时 B 会立刻写入成功。
    time.sleep(0.5)
    commit_first.set()
    thread_a.join(20)
    thread_b.join(20)
    assert not thread_a.is_alive() and not thread_b.is_alive(), results
    assert results.get("a") == "committed", results
    assert str(results.get("b", "")).startswith("error:"), results
    with connection.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM bookings_booking WHERE room_id = %s AND status = 'confirmed'",
            [room.id],
        )
        assert cur.fetchone()[0] == 1
