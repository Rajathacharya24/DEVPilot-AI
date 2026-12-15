import { AppointmentRepository } from "./repository";

export interface Appointment {
  id: string;
  patientId: string;
  createdAt: string;
}

export type AppointmentId = string;

export class AppointmentService extends BaseService implements AppointmentOperations {
  constructor(private repository: AppointmentRepository) {}

  async createAppointment(payload: Appointment): Promise<Appointment> {
    return this.repository.save(payload);
  }

  findById(id: AppointmentId): Appointment | null {
    return this.repository.findById(id);
  }
}

export function formatAppointment(appointment: Appointment): string {
  return `${appointment.id} - ${appointment.patientId}`;
}

export const toAppointmentId = (value: string): AppointmentId => value.trim();
