package com.legoproject.backend;

import jakarta.persistence.Entity;
import jakarta.persistence.Column;
import com.fasterxml.jackson.annotation.JsonIgnore;
import java.time.Instant;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_user")
public class User {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(unique = true)
    private String username;
    private String password;

    // Null email identifies a legacy account created before verification.
    @Column(unique = true, length = 254)
    private String email;
    private Boolean emailVerified;
    @Column(unique = true, length = 64)
    private String verificationTokenHash;
    private Instant verificationExpiresAt;
    private Instant verificationSentAt;

    String emailAddress() { return email; }
    boolean emailPending() { return email != null && !Boolean.TRUE.equals(emailVerified); }
    Instant lastVerificationSent() { return verificationSentAt; }

    void requireEmailVerification(String normalizedEmail) {
        email = normalizedEmail;
        emailVerified = false;
    }

    void issueVerification(String hash, Instant sentAt, Instant expiresAt) {
        verificationTokenHash = hash;
        verificationSentAt = sentAt;
        verificationExpiresAt = expiresAt;
    }

    public User() {
    }

    public User(String username, String password) {
        this.username = username;
        this.password = password;
    }

    public Long getId() {
        return id;
    }

    public String getUsername() {
        return username;
    }

    @JsonIgnore
    public String getPassword() {
        return password;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}