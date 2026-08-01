"""Application constants for the Sauce Labs Demo App.

Contains timeouts, expected strings, error messages, and test data
constants used throughout the framework.
"""


class Timeouts:
    """Timeout constants for waits and operations."""

    MIN = 5
    SMALL = 10
    MEDIUM = 20
    DEFAULT = 30
    LARGE = 60
    EXTRA_LARGE = 120
    POLL_FREQUENCY = 0.5


class AppStrings:
    """Application string constants for validation."""

    APP_NAME = "Sauce Labs Demo"
    APP_PACKAGE = "com.swaglabsmobileapp"
    APP_ACTIVITY = ".MainActivity"

    # Login
    LOGIN_TITLE = "Sauce Labs"

    # Product
    PRODUCT_TITLE = "PRODUCTS"
    CART_TITLE = "YOUR CART"
    CHECKOUT_TITLE = "CHECKOUT: INFORMATION"
    CHECKOUT_OVERVIEW_TITLE = "CHECKOUT: OVERVIEW"
    CHECKOUT_COMPLETE_TITLE = "CHECKOUT: COMPLETE!"

    # Order completion
    ORDER_SUCCESS_TITLE = "THANK YOU FOR YOU ORDER"
    ORDER_SUCCESS_MESSAGE = "Your order has been dispatched, and will arrive just as fast as the pony can get there!"

    # Menu items
    MENU_ALL_ITEMS = "ALL ITEMS"
    MENU_ABOUT = "ABOUT"
    MENU_LOGOUT = "LOGOUT"
    MENU_RESET = "RESET APP STATE"


class ErrorMessages:
    """Error message constants for validation."""

    # Login errors
    LOCKED_OUT_USER = "Sorry, this user has been locked out."
    INVALID_CREDENTIALS = "Username and password do not match any user in this service."
    USERNAME_REQUIRED = "Username is required"
    PASSWORD_REQUIRED = "Password is required"

    # Checkout errors
    FIRST_NAME_REQUIRED = "First Name is required"
    LAST_NAME_REQUIRED = "Last Name is required"
    POSTAL_CODE_REQUIRED = "Postal Code is required"


class TestData:
    """Test data constants."""

    STANDARD_USER = "standard_user"
    LOCKED_OUT_USER = "locked_out_user"
    PROBLEM_USER = "problem_user"
    PERFORMANCE_GLITCH_USER = "performance_glitch_user"
    ERROR_USER = "error_user"
    VISUAL_USER = "visual_user"

    PASSWORD = "secret_sauce"

    # Product names
    BACKPACK = "Sauce Labs Backpack"
    BIKE_LIGHT = "Sauce Labs Bike Light"
    BOLT_TSHIRT = "Sauce Labs Bolt T-Shirt"
    FLEECE_JACKET = "Sauce Labs Fleece Jacket"
    ONESIE = "Sauce Labs Onesie"
    RED_TSHIRT = "Test.allTheThings() T-Shirt (Red)"


class DeviceCapabilities:
    """Device capability constants."""

    ANDROID_PLATFORM = "Android"
    IOS_PLATFORM = "iOS"
    UI_AUTOMATOR = "UiAutomator2"
    XCUI_TEST = "XCUITest"
