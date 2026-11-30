package com.legoproject.backend;

import org.springframework.web.bind.annotation.*;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.web.server.ResponseStatusException;
import java.util.Map;

@RestController
public class UserController {
    private final UserService userService;
    private final VerificationMailer mailer;

    public UserController(UserService userService, VerificationMailer mailer) {
        this.userService = userService;
        this.mailer = mailer;
    }

    public record RegistrationRequest(String username, String email, String password) {}
    public record Credentials(String username, String password) {}
    public record TokenRequest(String token) {}

    @PostMapping("/api/register")
    public ResponseEntity<?> register(@RequestBody RegistrationRequest request) {
        mailer.requireConfigured();
        UserService.Verification delivery;
        try {
            delivery = userService.register(request.username(), request.email(), request.password());
        } catch (DataIntegrityViolationException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Username or email already exists");
        }
        return deliver(delivery);
    }

    @PostMapping("/api/resend-verification")
    public ResponseEntity<?> resend(@RequestBody Credentials request) {
        mailer.requireConfigured();
        UserService.Verification delivery = userService.resend(request.username(), request.password());
        return deliver(delivery);
    }

    private ResponseEntity<?> deliver(UserService.Verification delivery) {
        if (!mailer.send(delivery)) {
            return ResponseEntity.status(HttpStatus.ACCEPTED).body(Map.of(
                    "message", "Account remains unverified. Email delivery failed. Wait 60 seconds and use Resend verification.",
                    "emailSent", false));
        }
        return ResponseEntity.ok(Map.of("message",
                "Verification email sent. Open the link in your email, confirm, then log in.", "emailSent", true));
    }

    @PostMapping("/api/login")
    public UserResponse login(@RequestBody Credentials request) {
        User user = userService.login(request.username(), request.password());
        return new UserResponse(user.getId(), user.getUsername());
    }

    @PostMapping("/api/verify-email")
    public Map<String, String> verify(@RequestBody TokenRequest request) {
        userService.verify(request.token());
        return Map.of("message", "Email verified! Return to Brick Wallet and log in.");
    }

    // The token lives in the URL fragment, never in a GET query or server access log.
    // Clicking the confirmation button, not fetching the link, consumes it.
    @GetMapping(value = "/api/verify-email", produces = MediaType.TEXT_HTML_VALUE)
    public ResponseEntity<String> verificationPage() {
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .header("Referrer-Policy", "no-referrer")
                .header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
                .body("""
                <!doctype html><html lang="en"><head><meta charset="utf-8">
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <title>Verify email | Brick Wallet</title>
                <style>
                body{margin:0;padding:24px;background:#efe9d8;color:#24231c;font:16px system-ui;display:grid;place-items:center;min-height:85vh}
                main{max-width:440px;background:#fff;padding:32px;border:2px solid #24231c;border-radius:16px;box-shadow:6px 6px #24231c}
                b{color:#c31f2c}button{background:#c31f2c;color:white;padding:14px 20px;border:0;border-radius:8px;font-weight:bold;cursor:pointer}
                button:disabled{opacity:.55}p{line-height:1.6}
                </style></head><body><main><b>BRICK WALLET</b><h1>Verify your email</h1>
                <p>Confirm that you own this email address to activate your account.</p>
                <button id="verify" type="button">Verify email address</button><p id="status" role="status"></p>
                <p>After verification, return to the Brick Wallet website and log in with your username and password.</p>
                </main><script>
                const token=new URLSearchParams(location.hash.slice(1)).get('token');
                history.replaceState(null,'',location.pathname);
                const button=document.getElementById('verify'), status=document.getElementById('status');
                if(!token){button.disabled=true;status.textContent='Missing verification token. Reopen the original email link.';}
                button.addEventListener('click',async()=>{
                  button.disabled=true;status.textContent='Verifying...';
                  try{
                    const csrfResponse=await fetch('/api/csrf',{credentials:'same-origin'});
                    if(!csrfResponse.ok)throw Error('Could not initialize security. Reopen the email link and try again.');
                    const csrf=await csrfResponse.json();
                    const response=await fetch('/api/verify-email',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json',[csrf.headerName]:csrf.token},body:JSON.stringify({token})});
                    if(!response.ok){status.textContent=response.status===400?'This link is invalid, expired, or already used. Log in or request a new verification email.':'Verification failed. Reopen the email link and try again.';return;}
                    status.textContent='Email verified! You can now log in to Brick Wallet and BrickIntel.';
                  }catch(error){status.textContent=error.message;button.disabled=false;}
                });
                </script></body></html>
                """);
    }
}
