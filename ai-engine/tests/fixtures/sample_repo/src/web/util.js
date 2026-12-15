import { formatAppointment } from "./service";

export function logAppointment(appointment) {
  console.log(formatAppointment(appointment));
}

export const trimText = (value) => value.trim();
