package com.legoproject.backend;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.mail.MailException;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import java.net.URI;

@Service
public class VerificationMailer {
    private final JavaMailSender sender;
    private final String from;
    private final String password;
    private final String baseUrl;

    public VerificationMailer(JavaMailSender sender,
            @Value("${spring.mail.username:}") String from,
            @Value("${spring.mail.password:}") String password,
            @Value("${brickwallet.verification.base-url}") String baseUrl) {
        this.sender = sender;
        this.from = from;
        this.password = password;
        this.baseUrl = baseUrl.replaceAll("/+$", "");
    }

    void requireConfigured() {
        if (from.isBlank() || password.isBlank()) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Email sending is not configured");
        }
        try {
            URI uri = URI.create(baseUrl);
            boolean local = "localhost".equalsIgnoreCase(uri.getHost()) || "127.0.0.1".equals(uri.getHost());
            if (uri.getHost() == null || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null
                    || !("https".equals(uri.getScheme()) || (local && "http".equals(uri.getScheme())))) {
                throw new IllegalArgumentException();
            }
        } catch (IllegalArgumentException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Verification base URL is not configured correctly");
        }
    }

    boolean send(UserService.Verification verification) {
        String link = baseUrl + "/api/verify-email#token=" + verification.token();
        SimpleMailMessage message = new SimpleMailMessage();
        message.setFrom(from);
        message.setTo(verification.email());
        message.setSubject("Verify your Brick Wallet account");
        message.setText("Welcome to Brick Wallet!\n\nVerify your email to activate your account:\n"
                + link + "\n\nThis single-use link expires after 24 hours. If you did not create this account, ignore this email.");
        try {
            sender.send(message);
            return true;
        } catch (MailException e) {
            // Do not log tokens, credentials, or email message content.
            return false;
        }
    }
}
