import datetime
from typing import List, Optional

from .models import Appointment, AppointmentRepository


class AppointmentService(BaseService):
    """Application service for appointments."""

    def __init__(self, repository: AppointmentRepository) -> None:
        self.repository = repository

    def create_appointment(self, appointment: Appointment) -> Appointment:
        appointment.created_at = datetime.datetime.now(datetime.timezone.utc)
        return self.repository.save(appointment)

    @staticmethod
    def format_title(patient_name: str) -> str:
        return f"Appointment for {patient_name}"


def build_default_service(repository: AppointmentRepository) -> AppointmentService:
    return AppointmentService(repository)
