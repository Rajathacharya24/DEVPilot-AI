package com.example.appointment;

import java.util.List;
import com.example.appointment.repository.AppointmentRepository;

/**
 * Creates and queries appointments.
 */
public class AppointmentService extends BaseService implements AppointmentOperations, Auditable {
    private final AppointmentRepository repository;
    private static int counter = 0;

    public AppointmentService(AppointmentRepository repository) {
        this.repository = repository;
    }

    public Appointment createAppointment(Appointment appointment) {
        counter++;
        return repository.save(appointment);
    }

    public List<Appointment> findByPatient(String patientId) {
        return repository.findByPatientId(patientId);
    }

    private void validate(Appointment appointment) {
        if (appointment == null) {
            throw new IllegalArgumentException("appointment");
        }
    }
}
