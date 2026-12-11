export function formatMoney(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return "--";
  }
  if (number === Math.round(number)) {
    return String(number);
  }
  return number.toFixed(2);
}
