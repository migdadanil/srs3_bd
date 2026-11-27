from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import DatabaseError
from django.test import TestCase
from rest_framework.test import APITestCase

from .models import Category, Ticket

User = get_user_model()


class TicketAPITests(APITestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="student_test")
        self.other = User.objects.create_user(username="other_student")
        self.admin = User.objects.create_user(
            username="admin_test", is_staff=True
        )

        self.category = Category.objects.create(name="Деканат")

        self.ticket = Ticket.objects.create(
            title="Запрос справки",
            category=self.category,
            owner=self.student,
        )

        self.foreign_ticket = Ticket.objects.create(
            title="Чужое обращение",
            category=self.category,
            owner=self.other,
        )

        self.url = f"/api/tickets/{self.ticket.pk}/"
        self.client.force_login(self.student)

    def test_anonymous_access(self):
        self.client.logout()
        response = self.client.get("/api/tickets/")
        self.assertEqual(response.status_code, 403)

    def test_categories(self):
        response = self.client.get("/api/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["name"], "Деканат")

    def test_student_sees_own_tickets(self):
        response = self.client.get("/api/tickets/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.ticket.pk)

    def test_foreign_ticket_is_hidden(self):
        response = self.client.get(
            f"/api/tickets/{self.foreign_ticket.pk}/"
        )
        self.assertEqual(response.status_code, 404)

    def test_admin_sees_all_tickets(self):
        self.client.force_login(self.admin)
        response = self.client.get("/api/tickets/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_create_ticket(self):
        response = self.client.post(
            "/api/tickets/",
            {
                "title": "Получение справки",
                "category": self.category.pk,
                "status": "new",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        ticket = Ticket.objects.get(pk=response.data["id"])
        self.assertEqual(ticket.owner, self.student)
        self.assertEqual(ticket.status, "new")

    def test_short_title(self):
        response = self.client.post(
            "/api/tickets/",
            {"title": "АБ", "category": self.category.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_valid_status_transition(self):
        response = self.client.patch(
            self.url, {"status": "progress"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.patch(
            self.url, {"status": "done"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, "done")

    def test_invalid_status_transition(self):
        response = self.client.patch(
            self.url, {"status": "done"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, "new")

    def test_delete_ticket(self):
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            Ticket.objects.filter(pk=self.ticket.pk).exists()
        )


class MonitoringTests(TestCase):
    def test_healthz(self):
        response = self.client.get(
            "/healthz/", HTTP_ACCEPT="text/html"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_readyz(self):
        response = self.client.get("/readyz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database"], "connected")

    def test_database_unavailable(self):
        with patch(
            "config.urls.connection.cursor",
            side_effect=DatabaseError("Private connection details"),
        ):
            response = self.client.get("/readyz/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["database"], "unavailable")
        self.assertNotContains(
            response, "Private connection details", status_code=503
        )

    def test_status_dashboard(self):
        response = self.client.get("/status/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "OPERATIONAL")


class SeedTests(TestCase):
    def test_repeated_seed(self):
        output = StringIO()

        call_command("seed_mai_data", stdout=output)
        categories = Category.objects.count()
        tickets = Ticket.objects.count()

        self.assertEqual(categories, 4)
        self.assertEqual(tickets, 6)

        call_command("seed_mai_data", stdout=output)

        self.assertEqual(Category.objects.count(), categories)
        self.assertEqual(Ticket.objects.count(), tickets)

        statuses = set(
            Ticket.objects.values_list("status", flat=True)
        )
        self.assertEqual(statuses, {"new", "progress", "done"})

        user = User.objects.get(username="student_mai")
        self.assertFalse(user.has_usable_password())
