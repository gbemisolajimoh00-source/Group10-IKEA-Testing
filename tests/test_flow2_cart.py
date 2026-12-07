"""
Flow 2: Add a product to the shopping cart and update the quantity on IKEA Canada.
The test stops before checkout and never completes a purchase.

Data-driven: products and quantities come from data/cart_items.csv.
Negative:    invalid discount codes come from data/invalid_discount_codes.csv
             and must show IKEA's "Please enter a valid discount code." error.
"""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC

from conftest import CART_URL, accept_cookies, parse_price, read_csv, safe_click

PDP_NAME = (By.CSS_SELECTOR, "h1 .pipcom-price-module__name-decorator")
PDP_PRICE = (By.CSS_SELECTOR, ".pipcom-price-module__current-price")
ADD_TO_CART = (By.XPATH, "//button[contains(normalize-space(.), 'Add to cart')]")
ADDED_MESSAGE = (By.XPATH, "//*[contains(text(), 'Added to shopping cart') or contains(text(), 'was added to your shopping bag')]")
CART_BADGE = (By.CSS_SELECTOR, ".hnf-navbar__shopping-cart-badge .hnf-badge__label")
CART_ITEM_NAME = (By.CSS_SELECTOR, ".cart-ingka-price-module__name-decorator")
CART_QTY_INPUT = (By.CSS_SELECTOR, "input.cart-ingka-quantity-stepper__input")
CART_TOTAL = (By.CSS_SELECTOR, "tr#order-summary-total .cart-ingka-price__sr-text")
DISCOUNT_TOGGLE = (By.XPATH, "//button[contains(normalize-space(.), 'Apply discount code')]")
DISCOUNT_INPUT = (By.ID, "discountcode-input")
DISCOUNT_APPLY = (By.XPATH, "//input[@id='discountcode-input']/ancestor::form//button")
DISCOUNT_ERROR = (By.ID, "discount-code__error")


def add_product_to_cart(driver, wait, product_path):
    """Open a product page, add it to the cart, and return its name and unit price."""
    driver.get("https://www.ikea.com" + product_path)
    accept_cookies(driver)
    name = wait.until(EC.visibility_of_element_located(PDP_NAME)).text.strip()
    unit_price = parse_price(wait.until(EC.visibility_of_element_located(PDP_PRICE)).text)
    safe_click(driver, wait.until(EC.element_to_be_clickable(ADD_TO_CART)))
    wait.until(EC.visibility_of_element_located(ADDED_MESSAGE))
    return name, unit_price


def cart_total(wait):
    return parse_price(wait.until(EC.presence_of_element_located(CART_TOTAL)).get_attribute("textContent"))


@pytest.mark.parametrize("row", read_csv("cart_items.csv"), ids=lambda r: f"{r['product_path'].split('/')[-2]}-x{r['quantity']}")
def test_add_to_cart_and_update_quantity(driver, wait, row):
    quantity = int(row["quantity"])

    name, unit_price = add_product_to_cart(driver, wait, row["product_path"])

    # Assertion 1: the cart icon shows 1 item after adding
    assert wait.until(EC.visibility_of_element_located(CART_BADGE)).text == "1"

    driver.get(CART_URL)
    cart_name = wait.until(EC.visibility_of_element_located(CART_ITEM_NAME)).text.strip()

    # Assertion 2: the product in the cart is the one we added
    assert cart_name == name, f"Cart shows '{cart_name}', expected '{name}'"

    # Update the quantity from the CSV
    qty_box = wait.until(EC.element_to_be_clickable(CART_QTY_INPUT))
    qty_box.send_keys(Keys.CONTROL, "a")
    qty_box.send_keys(str(quantity), Keys.TAB)
    wait.until(EC.text_to_be_present_in_element(CART_BADGE, str(quantity)))

    # Assertion 3: the quantity box and the cart icon both show the new quantity
    assert driver.find_element(*CART_QTY_INPUT).get_attribute("value") == str(quantity)
    assert driver.find_element(*CART_BADGE).text == str(quantity)

    # Assertion 4: the total equals unit price x quantity
    expected = round(unit_price * quantity, 2)
    wait.until(lambda d: cart_total(wait) == expected)
    assert cart_total(wait) == expected, f"Total {cart_total(wait)} != {unit_price} x {quantity}"


@pytest.mark.parametrize("row", read_csv("invalid_discount_codes.csv"), ids=lambda r: r["discount_code"])
def test_invalid_discount_code_shows_error(driver, wait, row):
    code = row["discount_code"]

    add_product_to_cart(driver, wait, "/ca/en/p/billy-bookcase-white-20522046/")
    driver.get(CART_URL)
    total_before = cart_total(wait)

    safe_click(driver, wait.until(EC.element_to_be_clickable(DISCOUNT_TOGGLE)))
    code_box = wait.until(EC.visibility_of_element_located(DISCOUNT_INPUT))
    code_box.send_keys(code)
    safe_click(driver, wait.until(EC.element_to_be_clickable(DISCOUNT_APPLY)))
    error = wait.until(EC.visibility_of_element_located(DISCOUNT_ERROR))

    # Negative assertions: an error message appears, the field is flagged, and no discount is applied
    assert "Please enter a valid discount code" in error.text, f"Unexpected error text: {error.text!r}"
    assert driver.find_element(*DISCOUNT_INPUT).get_attribute("aria-invalid") == "true"
    assert cart_total(wait) == total_before, "The total changed after an invalid discount code"
