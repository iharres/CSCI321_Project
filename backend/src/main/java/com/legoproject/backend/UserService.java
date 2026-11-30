package com.legoproject.backend;

import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;

@Service
public class UserService {
    private static final SecureRandom RANDOM = new SecureRandom();
    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;

    public UserService(UserRepository userRepository, PasswordEncoder passwordEncoder) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
    }

    // Internal delivery object, not returned to the browser.
    record Verification(String email, String token) {}

    static String normalizeEmail(String input) {
        String email = input == null ? "" : input.strip().toLowerCase(Locale.ROOT);
        if (email.length() > 254 || !email.matches("[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:[.][a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter a valid email address");
        }
        String local = email.substring(0, email.indexOf('@'));
        if (local.startsWith(".") || local.endsWith(".") || local.contains("..")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter a valid email address");
        }
        return email;
    }

    @Transactional
    public Verification register(String username, String email, String password) {
        String normalized = normalizeEmail(email);
        if (username == null || username.isBlank() || username.length() > 64 || !username.equals(username.strip())
                || password == null || password.length() < 8 || password.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Use a username up to 64 characters and a password of at least 8 characters (maximum 72 UTF-8 bytes)");
        }
        if (userRepository.findByUsername(username).isPresent() || userRepository.existsByEmail(normalized)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Username or email already exists");
        }
        User user = new User(username, passwordEncoder.encode(password));
        user.requireEmailVerification(normalized);
        Verification delivery = issue(user);
        userRepository.saveAndFlush(user);
        return delivery;
    }

    @Transactional
    public Verification resend(String username, String password) {
        User user = userRepository.findLockedByUsername(username == null ? "" : username)
                .orElseThrow(UserService::invalidCredentials);
        if (password == null || !passwordEncoder.matches(password, user.getPassword())) throw invalidCredentials();
        if (!user.emailPending()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "This account does not need verification");
        }
        Instant now = Instant.now();
        if (user.lastVerificationSent() != null && user.lastVerificationSent().plusSeconds(60).isAfter(now)) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Wait 60 seconds before requesting another email");
        }
        return issue(user);
    }

    private Verification issue(User user) {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        Instant now = Instant.now();
        user.issueVerification(digest(token), now, now.plus(24, ChronoUnit.HOURS));
        return new Verification(user.emailAddress(), token);
    }

    @Transactional
    public void verify(String token) {
        if (token == null || !token.matches("[A-Za-z0-9_-]{43}")
                || userRepository.consumeVerification(digest(token), Instant.now()) != 1) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid, expired or already used verification link");
        }
    }

    static String digest(String token) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    private static ResponseStatusException invalidCredentials() {
        return new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid username or password");
    }

    public User login(String username, String password) {
        User user = userRepository.findByUsername(username == null ? "" : username).orElseThrow(UserService::invalidCredentials);
        if (password == null || !passwordEncoder.matches(password, user.getPassword())) throw invalidCredentials();
        if (user.emailPending()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Verify your email before logging in");
        }
        return user;
    }
}
