package com.legoproject.backend;

import java.time.LocalDate;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;

@Entity
public class LegoSet {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String setNumber;
    private String name;
    private double purchasePrice;
    private double currentValue;
    private String condition;
    private LocalDate purchaseDate;

    @ManyToOne
    @JoinColumn(name = "user_id")
    private User user;

    public LegoSet() {
    }

    public LegoSet(String setNumber, String name, double purchasePrice, double currentValue) {
        this.setNumber = setNumber;
        this.name = name;
        this.purchasePrice = purchasePrice;
        this.currentValue = currentValue;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getSetNumber() {
        return setNumber;
    }

    public double getPurchasePrice() {
        return purchasePrice;
    }

    public double getCurrentValue() {
        return currentValue;
    }

    public LocalDate getPurchaseDate() { return purchaseDate; }
    public void setPurchaseDate(LocalDate purchaseDate) { this.purchaseDate = purchaseDate; }

    public String getCondition() {
        return condition;
    }

    public User getUser() {
        return user;
    }

    public double getProfit() {
        return currentValue - purchasePrice;
    }

    public double getReturnProfitPercent() {
        return ((currentValue - purchasePrice) / purchasePrice) * 100;
    }

    public void setCurrentValue(double currentValue) {
        this.currentValue = currentValue;
    }

    public void setName(String name) {
        this.name = name;
    }

    public void setPurchasePrice(double purchasePrice) {
        this.purchasePrice = purchasePrice;
    }

    public void setCondition(String condition) {
        this.condition = condition;
    }

    public void setUser(User user) {
        this.user = user;
    }
}


