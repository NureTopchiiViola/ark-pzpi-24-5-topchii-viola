constexpr double kAnnualInterestRate = 0.05;
constexpr int kMonthsInYear = 12;

double calculate_accrued_interest(double principal, int months) {
  const double years = static_cast<double>(months) 
/ kMonthsInYear;
    return principal * kAnnualInterestRate * years;
}