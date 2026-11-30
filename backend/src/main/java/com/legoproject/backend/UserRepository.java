package com.legoproject.backend;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.time.Instant;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface UserRepository extends JpaRepository<User, Long> {

    Optional<User> findByUsername(String username);
    boolean existsByEmail(String email);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select u from User u where u.username = :username")
    Optional<User> findLockedByUsername(@Param("username") String username);

    @Modifying(clearAutomatically = true)
    @Query("update User u set u.emailVerified = true, u.verificationTokenHash = null, u.verificationExpiresAt = null where u.verificationTokenHash = :hash and u.emailVerified = false and u.verificationExpiresAt > :now")
    int consumeVerification(@Param("hash") String hash, @Param("now") Instant now);

}