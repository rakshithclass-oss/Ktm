import time
from datetime import datetime, timedelta
from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.edge.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
import requests
import os
import re
import sys

# ====================================================================
# --- CONFIGURATION ---
# ====================================================================
LIST_PAGE_URL = "https://www.trademe.co.nz/a/motors/cars"
TARGET_URL = "https://www.may2025version01.dicewebfreelancers.com/index.php/my-ads"

USER_DATA_DIR = r"C:\Users\raksh\AppData\Local\Microsoft\Edge\User Data"
PROFILE_NAME = "Default"
EDGE_DRIVER_PATH = r"C:\Users\raksh\Downloads\driver\msedgedriver.exe"

# ====================================================================
# --- FILE PATH CONFIG ---
# ====================================================================
DOWNLOAD_DIR = "temp_ad_images"

def setup_download_directory():
    """Creates the temporary download directory if it doesn't exist and clears it."""
    if not os.path.exists(DOWNLOAD_DIR):
        os.makedirs(DOWNLOAD_DIR)
        print(f"Created temporary download directory: {DOWNLOAD_DIR}")
    else:
        # Clear old files before starting a new run
        for filename in os.listdir(DOWNLOAD_DIR):
            file_path = os.path.join(DOWNLOAD_DIR, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
            except Exception as e:
                print(f'Failed to delete {file_path}. Reason: {e}')
        print(f"Cleared existing files in {DOWNLOAD_DIR}.")

def download_images(image_urls):
    """Downloads images from URLs and returns a list of local file paths."""
    local_paths = []
    print("\n⏳ Starting image download...")
    
    if not image_urls:
        print("⚠️ No valid image URLs found to download.")
        return []
        
    for i, url in enumerate(image_urls):
        if not url.startswith('http'):
            continue
            
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            # Determine file extension
            content_type = response.headers.get('Content-Type', '').lower()
            if 'jpeg' in content_type or 'jpg' in url.lower():
                ext = '.jpg'
            elif 'png' in content_type or 'png' in url.lower():
                ext = '.png'
            else:
                ext = '.jpg'

            filename = f"image_{i+1}{ext}"
            local_path = os.path.abspath(os.path.join(DOWNLOAD_DIR, filename))
            
            with open(local_path, 'wb') as f:
                f.write(response.content)
            
            local_paths.append(local_path)
            print(f"    -> Downloaded and saved image {i+1} to: {local_path}")
            
        except Exception as e:
            print(f"    ❌ Failed to download image from {url}: {e}")
            
    print(f"✅ Finished download. {len(local_paths)} images ready for upload.")
    return local_paths

# ====================================================================
# --- DATE FORMATTING FUNCTIONS ---
# ====================================================================

def format_date_for_display(date_obj):
    """Format date object to YYYY-MM-DD format"""
    return date_obj.strftime("%Y-%m-%d")

def parse_date_string(date_str):
    """Parse date string and return datetime object"""
    if not date_str or date_str == ".":
        return None
    
    try:
        # Try different date formats
        formats = [
            "%d/%m/%Y",    # 17/12/2025
            "%Y-%m-%d",    # 2025-12-17
            "%d %b %Y",    # 17 Dec 2025
            "%d-%b-%Y",    # 17-Dec-2025
            "%b %d, %Y",   # Dec 17, 2025
            "%Y/%m/%d",    # 2025/12/17
            "%d/%m/%y",    # 17/12/25
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        
        # If no format matches, return None
        return None
    except Exception:
        return None

# ====================================================================
# --- FAST JAVASCRIPT PASTE FUNCTION ---
# ====================================================================

def js_paste_value(driver, element, value):
    """Uses JavaScript to set the value of an input/textarea field directly."""
    script = f"arguments[0].value = arguments[1];"
    driver.execute_script(script, element, value)

# ====================================================================
# ⭐ --- TINYMCE DESCRIPTION PASTE FUNCTION (FAST INNERHTML FIX) --- ⭐
# ====================================================================

def paste_description_in_tinymce(driver, description_text):
    """
    Switches to the TinyMCE iframe, pastes the description using fast 
    JavaScript innerHTML injection, and switches back, forcing a change event.
    """
    TINYMCE_IFRAME_ID = "description_ifr" 
    TINYMCE_BODY_XPATH = "//body[@id='tinymce']"
    TINYMCE_TEXTAREA_ID = "description" # The ID of the original textarea

    if not description_text or description_text == '.' or description_text == '(.)':
        print("   ⚠️ Skipping TinyMCE paste: Description text is empty or default.")
        return False

    print(f"Attempting **FASTEST** TinyMCE paste (InnerHTML Injection): {description_text[:50]}...")

    # --- CRITICAL FIX: CHARACTER FILTERING & JS ESCAPING ---
    try:
        # 1. Sanitize text for non-ASCII characters (Strips emojis, special symbols)
        filtered_text = description_text.encode('ascii', 'ignore').decode('ascii').strip()
        
        # 2. Escape single quotes, newlines, and carriage returns for safe JS injection as innerHTML
        # Use <br> for newlines inside the HTML content
        final_html_content = filtered_text.replace("'", "\\'").replace('\n', '<br>').replace('\r', '')

    except Exception as char_e:
        print(f"   ❌ ERROR during character filtering: {char_e}. Using original text as fallback.")
        final_html_content = description_text.strip().replace("'", "\\'").replace('\n', '<br>').replace('\r', '')

    try:
        # 1. Wait for iframe and switch to it
        print(f"   ➡️ Waiting for and switching to iframe: {TINYMCE_IFRAME_ID}")
        WebDriverWait(driver, 10).until(
             EC.frame_to_be_available_and_switch_to_it((By.ID, TINYMCE_IFRAME_ID))
        )

        # 2. Find TinyMCE editor body
        body = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.XPATH, TINYMCE_BODY_XPATH))
        )

        # 3. FAST PASTE: Use JavaScript to set the innerHTML 
        script = f"arguments[0].innerHTML = '{final_html_content}';"
        driver.execute_script(script, body)

        print("   ✅ Description pasted successfully and **QUICKLY** using innerHTML!")

        # 4. Return to main page
        driver.switch_to.default_content()
        print("   ⬅️ Switched focus back to default content.")
        
        # 5. CRUCIAL STEP: Force TinyMCE to update the hidden textarea for submission
        driver.execute_script(f"var editor = tinymce.get('{TINYMCE_TEXTAREA_ID}'); if (editor) {{ editor.fire('change'); }}")
        
        return True

    except Exception as e:
        print(f"   ❌ CRITICAL ERROR during TinyMCE paste: {type(e).__name__} - {e}")
        
        # Always try to switch back to default content if the error occurred inside the frame
        try:
            driver.switch_to.default_content()
        except:
            pass
        return False

# ====================================================================
# --- TARGET SITE SELECTORS ---
# ====================================================================
IMAGE_UPLOAD_INPUT_XPATH = "//input[@type='file' and @name='images[]']"
FINAL_SUBMIT_BUTTON_XPATH = '//button[contains(text(), "Post Ad")]'
PRIVACY_BUTTON_XPATH = '//*[@id="privacy"]'
ADD_POST_BUTTON_XPATH = '/html/body/div/div/nav/div[2]/ul/li[6]/a'
ADD_POST_TITLE_INPUT_XPATH = '//*[@id="title"]'

# CATEGORY SELECTORS (CSS Selectors)
MAIN_CATEGORY_DROPDOWN_XPATH = 'select#category' 
SUB_CATEGORY_DROPDOWN_XPATH = '#jomcl_category_6_1 > #category'
TRIM_EDITION_DROPDOWN_XPATH = '#jomcl_category_8_1 > #category'

# METADATA SELECTORS
CURRENCY_DROPDOWN_CSS = 'select#currency'
TAG_ID_DROPDOWN_CSS = 'select#tagid'
LOCATION_DROPDOWN_CSS = 'select#location'

# SEARCH SELECTORS
SEARCH_INPUT_XPATH = '//*[@id="search"]'
SEARCH_BUTTON_XPATH = '//*[@id="jcsForm"]/div[1]/div/button[1]'
SEARCH_RESULTS_TABLE_XPATH = '//*[@id="jomcl-table"]/div[2]/div[1]'

# TARGET SITE VALUES 
CATEGORY_OPTION_VALUE_1 = "6" # Vehicles 
SUB_CATEGORY_VALUE_2 = "8" # Parts
TRIM_EDITION_SELECT_VALUE_3 = "32" # Value to select in dropdown

# METADATA VALUES
CURRENCY_VALUE = "USD" 
TAG_ID_VALUE = "1"    
LOCATION_VALUE = "34"

# ====================================================================
# --- TRADEME FIELD MAPPING ---
# ====================================================================
FIELD_PASTE_MAP = {
    'Kilometer': "//*[@id='exf_25']", 
    'Fuel': "//*[@id='exf_28']",
    'Engine CC': "//*[@id='exf_29']", 
    'Body Type': "//*[@id='exf_26']",
    'Transmission': "//*[@id='exf_30']", 
    'Cylinders': "//*[@id='exf_34']",
    'Year': "//*[@id='exf_32']", 
    'Number plate': "//*[@id='exf_31']",
    'Exterior colour': "//*[@id='exf_33']", 
    'Doors': "//*[@id='exf_35']",
    'Import history': "//*[@id='exf_36']", 
    'Asking Price': "//*[@id='exf_37']",
    'safety_rating': "//*[@id='exf_12']", 
    'overall_safety': "//*[@id='exf_42']",
    'Buy Now': "//*[@id='exf_38']", 
    'Starting Price': "//*[@id='exf_39']",
    'On-Road Cost': "//*[@id='exf_40']", 
    'Seats': "//*[@id='exf_27']", 
    'energy_rating': "//*[@id='exf_41']", 
    'carbon_rating': "//*[@id='exf_43']", 
    'driver_rating': "//*[@id='exf_44']", 
    'Listing Date': "//*[@id='exf_45']", 
    'Source Link': "//*[@id='exf_46']",
    'Seller located in': "//*[@id='jomclslide-postad']/div[3]/div[1]/div/textarea",
    'Model Detail': "//*[@id='exf_47']",  # Added for Model Detail field
}

# ====================================================================
# --- TRADEME XPATHS ---
# ====================================================================
LOC_PRIVATE_XP = "/html/body/tm-root/div[1]/main/div/tm-new-listing/tm-private-listing/div[4]/div[1]/tm-listing-date-city/div/span[1]"
LOC_DEALER_XP = "/html/body/tm-root/div[1]/main/div/tm-new-listing/tm-dealer-listing/div[3]/div[1]/tm-listing-date-city/div/span[3]"

RATING_BASE = "//tm-listing-ratings/div/div/div"
ENERGY_XP = f"{RATING_BASE}[1]//tm-listing-ratings-star/div"
SAFETY_XP = f"{RATING_BASE}[2]//tm-listing-ratings-star/div"
CARBON_XP = f"{RATING_BASE}[3]//tm-listing-ratings-star/div"
DRIVER_XP = f"{RATING_BASE}[4]//tm-listing-ratings-star/div"

# NEW: Button and container for expanded details
SHOW_DETAILS_BUTTON_XPATH = "//button[contains(text(), 'Show all basic details')]"
EXPANDED_DETAILS_CONTAINER_XPATH = "/html/body/tm-root/div[2]/tg-tab-trap/div[2]/div"

# ====================================================================
# --- EXPANDED DETAILS EXTRACTION FUNCTION ---
# ====================================================================

def extract_expanded_details(driver, wait):
    """Clicks 'Show all basic details' button and extracts the expanded data."""
    print("\n" + "=" * 60)
    print("Attempting to click 'Show all basic details' button...")
    
    try:
        # Find and click the button
        button = wait.until(
            EC.element_to_be_clickable((By.XPATH, SHOW_DETAILS_BUTTON_XPATH))
        )
        
        # Scroll to button and click using JavaScript
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
        driver.execute_script("arguments[0].click();", button)
        
        print("✅ Button clicked. Waiting for data to expand...")
        time.sleep(2)  # 2 seconds for expansion
        
        # Wait for the specific container to become visible
        details_container = wait.until(
            EC.visibility_of_element_located((By.XPATH, EXPANDED_DETAILS_CONTAINER_XPATH))
        )
        
        # Extract and print the text
        extracted_data = details_container.text
        
        print("\n--- EXTRACTED EXPANDED VEHICLE DETAILS ---")
        print(extracted_data)
        print("-------------------------------------------")
        
        return extracted_data
        
    except TimeoutException:
        print("⚠️ 'Show all basic details' button not found or container didn't appear.")
        return None
    except Exception as e:
        print(f"❌ Error extracting expanded details: {e}")
        return None

# ====================================================================
# --- COMPLETE DESCRIPTION EXTRACTION FUNCTION ---
# ====================================================================

def extract_complete_description(driver, wait):
    """Extracts the complete description including all text from the description section."""
    print("\n" + "=" * 60)
    print("Extracting complete description...")
    
    try:
        # First try to find and click "Show more" button if it exists
        try:
            show_more_button = driver.find_element(By.XPATH, "//button[contains(., 'Show more')]")
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", show_more_button)
            driver.execute_script("arguments[0].click();", show_more_button)
            print("✅ Clicked 'Show more' button for full description.")
            time.sleep(1)  # 1 second for expansion
        except:
            print("ℹ️ No 'Show more' button found or already expanded.")
        
        # Find the description container
        description_container = wait.until(
            EC.presence_of_element_located((By.TAG_NAME, "tm-motors-listing-description"))
        )
        
        # Extract all text from the description
        description_text = description_container.text.strip()
        
        # Also try to get text from tm-markdown element
        try:
            markdown_element = description_container.find_element(By.TAG_NAME, "tm-markdown")
            description_text = markdown_element.text.strip()
        except:
            pass
        
        print(f"✅ Extracted description ({len(description_text)} characters)")
        
        # Format the description nicely
        if description_text:
            # Remove excessive whitespace
            description_text = re.sub(r'\n\s*\n', '\n\n', description_text)
            # Ensure proper formatting
            formatted_description = description_text
            
            # Print a preview
            preview = description_text[:200] + "..." if len(description_text) > 200 else description_text
            print(f"📝 Description Preview: {preview}")
            
            return formatted_description
        
        return "."
        
    except Exception as e:
        print(f"❌ Error extracting complete description: {e}")
        return "."

# ====================================================================
# --- EXTRACT ALL TEXT CONTENT FROM PAGE ---
# ====================================================================

def extract_all_page_content(driver):
    """Extracts all readable text content from the page."""
    print("\n" + "=" * 60)
    print("Extracting all page content...")
    
    try:
        # Get all text from body (excluding script/style elements)
        all_text = driver.find_element(By.TAG_NAME, "body").text
        
        # Clean up the text
        lines = all_text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            if line and len(line) > 2:  # Skip very short lines
                cleaned_lines.append(line)
        
        # Join with proper spacing
        all_content = '\n'.join(cleaned_lines)
        
        print(f"✅ Extracted all page content ({len(all_content)} characters)")
        
        # Print sections
        sections = all_content.split('\n\n')
        print(f"📋 Found {len(sections)} content sections")
        
        return all_content
        
    except Exception as e:
        print(f"❌ Error extracting all page content: {e}")
        return "."

# ====================================================================
# --- PARSING EXPANDED DETAILS (UPDATED TO PRESERVE COMMAS) ---
# ====================================================================

def parse_expanded_details(expanded_text):
    """Parse the expanded details text into a dictionary with improved extraction."""
    parsed_details = {}
    
    if not expanded_text:
        return parsed_details
    
    print("\n--- PARSING EXPANDED DETAILS ---")
    
    # Split by lines and process each line
    lines = expanded_text.split('\n')
    
    # Track if we're in vehicle information section
    in_vehicle_info = False
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        
        # Skip empty lines
        if not line:
            i += 1
            continue
        
        # Check if this is the start of vehicle information section
        if line.lower() == "vehicle information":
            in_vehicle_info = True
            print("  Entered Vehicle Information section")
            i += 1
            continue
        
        # If we're in vehicle info section, look for key-value pairs
        if in_vehicle_info:
            # This line might be a key, check if next line exists and is not a section header
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                
                # Check if this line looks like a key (not too long, doesn't look like a value)
                if (len(line) < 30 and not line[0].isdigit() and 
                    not any(x in line.lower() for x in ['km', 'cc', 'new', 'automatic', 'diesel']) and
                    next_line and len(next_line) > 0):
                    
                    # Map the key to our field names
                    key_mapping = {
                        'odometer': 'Kilometer',
                        'body style': 'Body Type',
                        'fuel type': 'Fuel',
                        'transmission': 'Transmission',
                        'engine size': 'Engine CC',
                        'import history': 'Import history',
                        'exterior colour': 'Exterior colour',
                        'exterior color': 'Exterior colour',
                        'number plate': 'Number plate',
                        'license plate': 'Number plate',
                        'year': 'Year',
                        'model detail': 'Model Detail',
                        'model': 'Model Detail',
                        'seats': 'Seats',
                        'doors': 'Doors',
                        'cylinders': 'Cylinders',
                        'vehicle type': 'Body Type',
                        'body type': 'Body Type',
                        'fuel': 'Fuel',
                        'engine': 'Engine CC',
                        'engine cc': 'Engine CC',
                        'engine capacity': 'Engine CC'
                    }
                    
                    # Find matching key
                    matched_key = None
                    for pattern, field_name in key_mapping.items():
                        if pattern.lower() == line.lower() or pattern.lower() in line.lower():
                            matched_key = field_name
                            break
                    
                    if matched_key:
                        parsed_details[matched_key] = next_line
                        print(f"  Found: {matched_key} = {next_line}")
                        i += 2  # Skip both key and value
                        continue
        
        # Also check for colon-separated format
        if ':' in line:
            parts = line.split(':', 1)
            if len(parts) == 2:
                key = parts[0].strip()
                value = parts[1].strip()
                
                # Map to field names
                field_mapping = {
                    'Year': 'Year',
                    'Number plate': 'Number plate',
                    'Exterior colour': 'Exterior colour',
                    'Exterior color': 'Exterior colour',
                    'Doors': 'Doors',
                    'Import history': 'Import history',
                    'Cylinders': 'Cylinders',
                    'Fuel type': 'Fuel',
                    'Fuel': 'Fuel',
                    'Body style': 'Body Type',
                    'Body type': 'Body Type',
                    'Body': 'Body Type',
                    'Transmission': 'Transmission',
                    'Engine': 'Engine CC',
                    'Engine size': 'Engine CC',
                    'Engine capacity': 'Engine CC',
                    'Odometer': 'Kilometer',
                    'Kilometers': 'Kilometer',
                    'Kilometres': 'Kilometer',
                    'Seats': 'Seats',
                    'Model detail': 'Model Detail',
                    'Model': 'Model Detail',
                    'Vehicle type': 'Body Type'
                }
                
                for pattern, field_name in field_mapping.items():
                    if pattern.lower() == key.lower() or pattern.lower() in key.lower():
                        parsed_details[field_name] = value
                        print(f"  Found via colon: {field_name} = {value}")
                        break
        
        i += 1
    
    # Clean up and normalize extracted values - PRESERVE ORIGINAL FORMATTING
    for key, value in parsed_details.items():
        # Clean up kilometer values - preserve comma formatting
        if key == 'Kilometer':
            # Extract and preserve format like "59,000 km"
            km_match = re.search(r'(\d+(?:,\d+)*)\s*(?:km|kilometres|kilometers|kms)', value, re.IGNORECASE)
            if km_match:
                km_number = km_match.group(1)
                # Keep the original comma formatting, just ensure "km" suffix
                if 'km' not in value.lower():
                    parsed_details[key] = f"{km_number} km"
                else:
                    parsed_details[key] = value
        
        # For Engine CC - PRESERVE THE ORIGINAL FORMAT "2,298 cc"
        elif key == 'Engine CC':
            # Keep the original value as-is, just ensure it has "cc" if missing
            if 'cc' not in value.lower():
                # Try to extract number and add "cc"
                cc_match = re.search(r'(\d+(?:,\d+)*)', value)
                if cc_match:
                    cc_number = cc_match.group(1)
                    parsed_details[key] = f"{cc_number} cc"
                else:
                    parsed_details[key] = value
            else:
                parsed_details[key] = value  # Keep original "2,298 cc"
        
        # Clean up year values
        elif key == 'Year':
            year_match = re.search(r'\b(19|20)\d{2}\b', value)
            if year_match:
                parsed_details[key] = year_match.group()
        
        # Clean up exterior color values
        elif key == 'Exterior colour':
            # Remove "exterior" suffix if present
            if 'exterior' in value.lower():
                parsed_details[key] = value.lower().replace('exterior', '').strip().title()
            else:
                parsed_details[key] = value.strip()
        
        # Clean up body type values
        elif key == 'Body Type':
            # Standardize body types but preserve case
            body_type_mapping = {
                'ute': 'Ute',
                'sedan': 'Sedan',
                'hatch': 'Hatchback',
                'hatchback': 'Hatchback',
                'wagon': 'Wagon',
                'suv': 'SUV',
                'coupe': 'Coupe',
                'convertible': 'Convertible',
                'van': 'Van',
                'truck': 'Truck'
            }
            
            for pattern, standard_name in body_type_mapping.items():
                if pattern in value.lower():
                    parsed_details[key] = standard_name
                    break
        
        # Clean up transmission values
        elif key == 'Transmission':
            if 'auto' in value.lower():
                parsed_details[key] = 'Automatic'
            elif 'manual' in value.lower():
                parsed_details[key] = 'Manual'
        
        # Clean up fuel type values
        elif key == 'Fuel':
            fuel_mapping = {
                'diesel': 'Diesel',
                'petrol': 'Petrol',
                'electric': 'Electric',
                'hybrid': 'Hybrid',
                'lpg': 'LPG',
                'cng': 'CNG'
            }
            
            for pattern, standard_name in fuel_mapping.items():
                if pattern in value.lower():
                    parsed_details[key] = standard_name
                    break
        
        # Clean up import history
        elif key == 'Import history':
            if 'nz' in value.lower() and 'new' in value.lower():
                parsed_details[key] = 'NZ New'
            elif 'imported' in value.lower():
                parsed_details[key] = 'Imported'
            elif 'japan' in value.lower():
                parsed_details[key] = 'Japanese Import'
    
    return parsed_details

# ====================================================================
# --- TARGET SITE FUNCTIONS ---
# ====================================================================

def select_location_dropdown(driver, wait):
    """Selects the predefined Location value (33) from the select#location dropdown."""
    print("Attempting to select Location Dropdown (select#location)...")
    try:
        location_dropdown = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, LOCATION_DROPDOWN_CSS))
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", location_dropdown)
        Select(location_dropdown).select_by_value(LOCATION_VALUE) 
        print(f"✅ Selected Location (select#location) value: **{LOCATION_VALUE}** (33).")
        return True
    except Exception as e:
        print(f"❌ ERROR selecting Location (select#location) value **{LOCATION_VALUE}**: {e}")
        return False

def click_privacy_button(driver, wait):
    """Clicks the privacy button using the provided XPath."""
    print("Attempting to click the Privacy Button...")
    try:
        time.sleep(0.1)  # 0.1 second delay
        privacy_button = wait.until(
            EC.element_to_be_clickable((By.XPATH, PRIVACY_BUTTON_XPATH))
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", privacy_button)
        privacy_button.click()
        print("✅ Successfully clicked the Privacy Button.")
        return True
    except Exception as e:
        print(f"❌ ERROR clicking Privacy Button ({PRIVACY_BUTTON_XPATH}): {e}")
        return False

def click_final_submit(driver, wait):
    """Clicks the final Post Ad/Submit button."""
    print("\nAttempting to click the **FINAL SUBMIT** button...")
    try:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);") 
        time.sleep(0.5)  # 0.5 second delay
        
        submit_button = wait.until(
            EC.element_to_be_clickable((By.XPATH, FINAL_SUBMIT_BUTTON_XPATH))
        )
        submit_button.click()
        print("✅ Successfully clicked the **FINAL SUBMIT** button.")
        return True
    except Exception as e:
        print(f"❌ ERROR clicking FINAL SUBMIT button ({FINAL_SUBMIT_BUTTON_XPATH}): {e}")
        return False

def upload_images_to_target(driver, wait, local_image_paths):
    """Finds the file input element and uses send_keys to upload all local files."""
    if not local_image_paths:
        print("⚠️ Skipping image upload: No local files available.")
        return False
        
    print("\n⏳ Starting image upload to target site...")
    
    # Format the file paths string for multi-file upload
    file_path_string = "\n".join(local_image_paths)
    
    try:
        # Find the <input type="file"> element using the robust XPath
        file_input = wait.until(
            EC.presence_of_element_located((By.XPATH, IMAGE_UPLOAD_INPUT_XPATH))
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", file_input)
        
        # Send the string of file paths to the input element
        file_input.send_keys(file_path_string)
        
        print(f"✅ Successfully sent {len(local_image_paths)} file paths to the upload field.")
        print("    (Image upload may take a moment to process on the target site...)")
        return True
        
    except Exception as e:
        print(f"❌ CRITICAL ERROR during image upload via file input ({IMAGE_UPLOAD_INPUT_XPATH}): {e}")
        return False

def paste_location_address(driver, wait, location_text):
    """Pastes the detailed location text into the Address textarea using JavaScript."""
    LOCATION_TEXTAREA_XPATH = FIELD_PASTE_MAP['Seller located in']
    print(f"Attempting FAST paste of Location Address into Textarea: {location_text[:30]}...")
    
    if not location_text or location_text == '.':
        print("   ⚠️ Skipping Location Address paste: Text is empty or default.")
        return False
        
    try:
        # Wait for and find the address field
        address_field = wait.until(
            EC.presence_of_element_located((By.XPATH, LOCATION_TEXTAREA_XPATH))
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", address_field)
        
        # Clear the field first
        driver.execute_script("arguments[0].value = '';", address_field)
        
        # Use fast JS injection to paste the value
        js_paste_value(driver, address_field, location_text) 
        print("✅ Location Address pasted successfully using JS.")
        
        # Trigger change event to ensure form recognizes the change
        driver.execute_script("arguments[0].dispatchEvent(new Event('change', { bubbles: true }));", address_field)
        return True
    except Exception as e:
        print(f"❌ ERROR pasting Location Address into Textarea ({LOCATION_TEXTAREA_XPATH}): {e}")
        return False

# ====================================================================
# --- SEARCH FUNCTIONS ---
# ====================================================================

def inject_title_into_search_field(driver, wait, scraped_title):
    """Inputs the scraped title string into the search field."""
    print("\n" + "~" * 40)
    print("Attempting to inject SCRAPED title into the search bar and click SEARCH...")
    
    try:
        search_input = wait.until(
            EC.presence_of_element_located((By.XPATH, SEARCH_INPUT_XPATH))
        )
        
        # Clear the field first
        search_input.clear()
        print("    ➡️ Search field cleared.")
        
        search_input.send_keys(scraped_title)
        
        search_button = wait.until(
            EC.element_to_be_clickable((By.XPATH, SEARCH_BUTTON_XPATH))
        )
        search_button.click()
        
        print(f"✅ Successfully searched for: **{scraped_title}**")
        
    except Exception as e:
        print(f"❌ Error during search operation (Input or Button): {e}")

    print("~" * 40)
    return scraped_title

# ====================================================================
# --- STAR RATING CONVERSION ---
# ====================================================================

STAR_RATING_MAP = {
    "0": "1", "0.0": "1",
    "0.5": "2", "0.5 star": "2", "0.5 stars": "2",
    "1": "3", "1.0": "3", "1 star": "3",
    "1.5": "4", "1.5 stars": "4",
    "2": "5", "2.0": "5", "2 stars": "5",
    "2.5": "6", "2.5 stars": "6",
    "3": "7", "3.0": "7", "3 stars": "7",
    "3.5": "8", "3.5 stars": "8",
    "4": "9", "4.0": "9", "4 stars": "9",
    "4.5": "10", "4.5 stars": "10",
    "5": "11", "5.0": "11", "5 stars": "11"
}

def convert_star_rating_to_dropdown_value(rating_text):
    """Convert star rating text to dropdown value (1-11)"""
    if not rating_text or rating_text == "N/A" or rating_text == ".":
        return "-1"
    
    rating_text = str(rating_text).lower().strip()
    
    match = re.search(r'(\d+(\.\d+)?)\s*(?:out of \d+)?\s*(?:star|stars)?', rating_text)
    
    if match:
        rating_num = match.group(1)
        
        if rating_num == "0":
            return "1"
        elif rating_num == "0.5":
            return "2"
        elif rating_num == "1":
            return "3"
        elif rating_num == "1.5":
            return "4"
        elif rating_num == "2":
            return "5"
        elif rating_num == "2.5":
            return "6"
        elif rating_num == "3":
            return "7"
        elif rating_num == "3.5":
            return "8"
        elif rating_num == "4":
            return "9"
        elif rating_num == "4.5":
            return "10"
        elif rating_num == "5":
            return "11"
        else:
            for key, value in STAR_RATING_MAP.items():
                if key in rating_text:
                    return value
    
    numbers = re.findall(r'\d+(\.\d+)?', rating_text)
    if numbers:
        first_num = numbers[0]
        if isinstance(first_num, tuple):
            first_num = first_num[0] if first_num[0] else "0"
        
        if not first_num or first_num == '.':
            return "-1"
            
        if "." in first_num:
            for key, value in STAR_RATING_MAP.items():
                if key == first_num:
                    return value
        else:
            try:
                int_num = int(first_num)
                if int_num <= 5:
                    dropdown_value = int_num * 2 + 1
                    if 1 <= dropdown_value <= 11:
                        return str(dropdown_value)
            except (ValueError, TypeError):
                return "-1"
    
    return "-1"

# ====================================================================
# --- VALUE CLEANING FUNCTIONS (UPDATED TO PRESERVE ENGINE CC COMMAS) ---
# ====================================================================

def format_value(value):
    """Format value - handle empty values"""
    if value == "N/A" or value is None or value == "":
        return "."
    return str(value).strip()

def clean_field_value(field_name, value):
    """Clean and format value based on field type - paste . for N/A values"""
    if value == "N/A" or value is None or value == "":
        return "."
    
    value = str(value).strip()
    
    # Handle star rating fields - convert to dropdown value
    if field_name in ["energy_rating", "safety_rating", "overall_safety", "carbon_rating", "driver_rating"]:
        return convert_star_rating_to_dropdown_value(value)
    
    # Clean based on field type
    if field_name == "Kilometer":
        km_match = re.search(r'(\d+(?:,\d+)*)', value)
        if km_match:
            km_number = km_match.group(1)
            km_number = km_number.replace(",", "")
            try:
                km_number = int(km_number)
                formatted_km = f"{km_number:,}km"
                return formatted_km
            except ValueError:
                try:
                    km_number = int(km_number)
                    return f"{km_number:,}km"
                except:
                    return value
        return value.strip()
    
    elif field_name == "Engine CC":
        # DO NOT REMOVE COMMAS - keep original format like "2,298 cc"
        # Just ensure it has proper spacing
        if 'cc' not in value.lower():
            return f"{value.strip()} cc"
        return value.strip()  # Keep original "2,298 cc" format
    
    elif field_name in ["Asking Price", "Starting Price", "Buy Now", "On-Road Cost"]:
        return value.strip()
    
    elif field_name == "Year":
        year_match = re.search(r'\b(19|20)\d{2}\b', value)
        if year_match:
            return year_match.group()
        return value
    
    elif field_name == "Listing Date":
        try:
            # Parse the date string
            date_obj = parse_date_string(value)
            if date_obj:
                return format_date_for_display(date_obj)
            
            # Try to extract date from "today", "30 days", etc.
            value_lower = value.lower()
            today = datetime.now()
            
            if "today" in value_lower:
                return format_date_for_display(today)
            elif "30 days" in value_lower or "month ago" in value_lower:
                return format_date_for_display(today - timedelta(days=30))
            
            # If it's already in the correct format, return as-is
            try:
                datetime.strptime(value, "%Y-%m-%d")
                return value
            except:
                pass
            
        except Exception:
            pass
        
        # Return current date as fallback in the new format
        return format_date_for_display(datetime.now())
    
    else:
        return value

# ====================================================================
# --- TRADEME EXTRACTION FUNCTIONS (UPDATED TO EXTRACT EVERYTHING) ---
# ====================================================================

def extract_rating(driver, xpath):
    try:
        element = driver.find_element(By.XPATH, xpath)
        aria = element.get_attribute("aria-label")
        return aria.strip() if aria else element.text.strip()
    except:
        return "N/A"

def extract_car_data(driver):
    """Extract ALL car data from TradeMe page including expanded details and complete description"""
    
    car_data = {
        "Title": ".", "Listing Date": ".", "Seller located in": ".",
        "Asking Price": ".", "Starting Price": ".", "Buy Now": ".", 
        "On-Road Cost": ".", "Description": ".",
        "energy_rating": ".", "safety_rating": ".", "overall_safety": ".",
        "carbon_rating": ".", "driver_rating": ".",
        "images": [], "is_auction": False,
        "Model Detail": ".",  # Added for Model Detail field
        "Complete Description": ".",  # For storing the complete description
        "All Page Content": ".",  # For storing all page content
    }
    
    # Pre-fill specification keys
    ICON_KEY_MAP = {
        "vehicle-odometer": "Kilometer", "vehicle-fuel": "Fuel",
        "vehicle-engine": "Engine CC", "vehicle-car": "Body Type",
        "vehicle-transmission": "Transmission", "vehicle-seat": "Seats"
    }
    TEXT_KEYS = ["Year", "Number plate", "Exterior colour", "Doors", "Import history", "Cylinders", "Model Detail"]
    
    for key in ICON_KEY_MAP.values():
        car_data[key] = "."
    for key in TEXT_KEYS:
        car_data[key] = "."
    
    try:
        wait = WebDriverWait(driver, 15)
        
        # Title
        try:
            car_data["Title"] = wait.until(EC.presence_of_element_located((By.TAG_NAME, "h1"))).text.strip()
        except:
            car_data["Title"] = "."

        # Location - FIXED: Search for "Seller located in" text in both selectors
        try:
            raw_location = ""
            
            # Try multiple approaches to find the location
            # 1. First try: Look for any element containing "Seller located in"
            try:
                location_elements = driver.find_elements(By.XPATH, "//*[contains(text(), 'Seller located in')]")
                if location_elements:
                    raw_location = location_elements[0].text.strip()
                    print(f"    Found location via text search: {raw_location}")
                else:
                    # 2. Second try: Look in the specific private listing location (span[1])
                    if driver.find_elements(By.XPATH, LOC_PRIVATE_XP):
                        raw_location = driver.find_element(By.XPATH, LOC_PRIVATE_XP).text
                        print(f"    Found location via private XPATH: {raw_location}")
                    # 3. Third try: Look in dealer listing location (span[3])
                    elif driver.find_elements(By.XPATH, LOC_DEALER_XP):
                        raw_location = driver.find_element(By.XPATH, LOC_DEALER_XP).text
                        print(f"    Found location via dealer XPATH: {raw_location}")
            except Exception as loc_error:
                print(f"    Location search error: {loc_error}")
            
            if raw_location:
                # Clean up the location text - remove "Seller located in" prefix
                # Keep the full value (e.g., "Milford, Auckland")
                location_clean = raw_location.replace("Seller located in", "").strip()
                car_data["Seller located in"] = location_clean
                print(f"    Extracted location: {location_clean}")
            else:
                car_data["Seller located in"] = "."
                print("    No location found")
        except Exception as e:
            print(f"    Error extracting location: {e}")
            car_data["Seller located in"] = "."

        # Listing Date - UPDATED FOR NEW FORMAT (YYYY-MM-DD)
        try:
            date_box = driver.find_element(By.TAG_NAME, "tm-listing-date-city").text.lower()
            today = datetime.now()
            if "today" in date_box:
                car_data["Listing Date"] = format_date_for_display(today)
            elif "30 days" in date_box or "month ago" in date_box:
                car_data["Listing Date"] = format_date_for_display(today - timedelta(days=30))
            else:
                car_data["Listing Date"] = format_date_for_display(today)
        except:
            car_data["Listing Date"] = format_date_for_display(datetime.now())

        # Pricing - Check for "current bid" (auction)
        try:
            price_xpath = "//tm-dealer-listing//tm-contact-box//tg-card | //tm-private-listing//tm-auction-pricing-box"
            container = wait.until(EC.presence_of_element_located((By.XPATH, price_xpath)))
            lines = [l.strip() for l in container.text.split("\n") if l.strip()]
            
            # Check if this is an auction (has "current bid")
            if any("current bid" in l.lower() for l in lines):
                print("\n[SKIPPED] Active auction detected (current bid found).")
                car_data["is_auction"] = True
                return car_data
                
            for i, line in enumerate(lines):
                text = line.lower()
                if "asking price" in text and i + 1 < len(lines):
                    car_data["Asking Price"] = lines[i + 1]
                elif "starting price" in text and i + 1 < len(lines):
                    car_data["Starting Price"] = lines[i + 1]
                elif "buy now" in text and i + 1 < len(lines):
                    if "$" in lines[i + 1]:
                        car_data["Buy Now"] = lines[i + 1]
                elif "on road costs" in text and i + 1 < len(lines):
                    car_data["On-Road Cost"] = lines[i + 1].replace("(On road costs)", "").strip()
        except:
            pass

        # ============================================================
        # NEW: EXTRACT EXPANDED DETAILS
        # ============================================================
        expanded_data = extract_expanded_details(driver, wait)
        if expanded_data:
            parsed_expanded = parse_expanded_details(expanded_data)
            # Update car_data with expanded details (overwrites existing values)
            for key, value in parsed_expanded.items():
                if key in car_data:
                    car_data[key] = value
                    print(f"    Updated from expanded details: {key} = {value}")
                elif key not in car_data:
                    car_data[key] = value
                    print(f"    Added new field from expanded details: {key} = {value}")
        
        # ============================================================
        # EXTRACT COMPLETE DESCRIPTION
        # ============================================================
        complete_description = extract_complete_description(driver, wait)
        if complete_description and complete_description != ".":
            car_data["Complete Description"] = complete_description
            print(f"✅ Extracted complete description ({len(complete_description)} characters)")
        
        # ============================================================
        # EXTRACT ALL PAGE CONTENT
        # ============================================================
        all_page_content = extract_all_page_content(driver)
        if all_page_content and all_page_content != ".":
            car_data["All Page Content"] = all_page_content
            print(f"✅ Extracted all page content ({len(all_page_content)} characters)")
        
        # Specifications (fallback if expanded details didn't extract everything)
        try:
            tags = driver.find_elements(By.TAG_NAME, "tg-tag")
            for tag in tags:
                try:
                    icon = tag.find_element(By.TAG_NAME, "tg-icon").get_attribute("name")
                    if icon in ICON_KEY_MAP:
                        # Only update if not already set from expanded details
                        if car_data[ICON_KEY_MAP[icon]] == ".":
                            car_data[ICON_KEY_MAP[icon]] = tag.text.strip()
                except: 
                    continue
            
            # Only extract attributes if they weren't already set from expanded details
            if any(car_data[key] == "." for key in TEXT_KEYS):
                attr_block = driver.find_element(By.TAG_NAME, "tm-vehicle-attributes").text
                attr_lines = [l.strip() for l in attr_block.split("\n") if l.strip()]
                for i, line in enumerate(attr_lines):
                    key = line.replace(":", "").strip()
                    if key in TEXT_KEYS and car_data[key] == ".":
                        car_data[key] = attr_lines[i+1] if i+1 < len(attr_lines) else "."
        except:
            pass

        # Ratings
        car_data["energy_rating"] = format_value(extract_rating(driver, ENERGY_XP))
        car_data["safety_rating"] = format_value(extract_rating(driver, SAFETY_XP))
        car_data["overall_safety"] = car_data["safety_rating"]
        car_data["carbon_rating"] = format_value(extract_rating(driver, CARBON_XP))
        car_data["driver_rating"] = format_value(extract_rating(driver, DRIVER_XP))

        # Description (legacy field - use Complete Description if available)
        try:
            if car_data["Complete Description"] != ".":
                car_data["Description"] = car_data["Complete Description"]
            else:
                desc_box = driver.find_element(By.TAG_NAME, "tm-motors-listing-description")
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", desc_box)
                time.sleep(1)  # 1 second delay
                
                try:
                    btn = driver.find_element(By.XPATH, "//button[contains(., 'Show more')]")
                    driver.execute_script("arguments[0].click();", btn)
                    time.sleep(1)  # 1 second delay
                except: 
                    pass
                
                desc_text = driver.find_element(By.TAG_NAME, "tm-markdown").text.strip()
                car_data["Description"] = desc_text if desc_text else "."
        except: 
            car_data["Description"] = "."

        # Images
        try:
            thumbs = driver.find_elements(By.XPATH, "//tm-gallery-thumbnail-slider//img")
            for img in thumbs[:5]:
                src = img.get_attribute("src")
                if src and ".jpg" in src.lower():
                    car_data["images"].append(src)
        except: 
            pass
        
        print("\n✅ TradeMe data extraction completed successfully!")
        print("📋 Extracted Data Summary:")
        print(f"   Title: {car_data['Title']}")
        print(f"   Description length: {len(car_data['Description'])} characters")
        print(f"   Complete Description length: {len(car_data['Complete Description'])} characters")
        print(f"   All Page Content length: {len(car_data['All Page Content'])} characters")
        
        # Print description preview
        if car_data["Description"] != "." and len(car_data["Description"]) > 0:
            preview = car_data["Description"][:300] + "..." if len(car_data["Description"]) > 300 else car_data["Description"]
            print(f"\n📝 Description Preview:\n{preview}")
        
        return car_data
        
    except Exception as e:
        print(f"❌ Error extracting TradeMe car data: {e}")
        import traceback
        traceback.print_exc()
        return car_data

# ====================================================================
# ⭐ --- OPTIMIZED FAST PASTING FUNCTION (EXACT TIMING AS REQUESTED) --- ⭐
# ====================================================================

def fast_paste_trademe_data(driver, wait, car_data, local_image_paths):
    """
    OPTIMIZED pasting function with EXACT timing as requested:
    1. Kilometer to TAG_ID_VALUE (including description) pasted quickly together
    2. Wait 10 seconds for image processing
    3. Same other functions
    """
    print("\n" + "=" * 60)
    print("Starting **OPTIMIZED FAST** form paste (TradeMe data)...")
    print("=" * 60)
    
    try:
        # 1. Click the Add Post button (Uses XPATH)
        add_post_button = wait.until(
            EC.element_to_be_clickable((By.XPATH, ADD_POST_BUTTON_XPATH))
        )
        add_post_button.click()
        print("➡️ Successfully clicked the 'Add Post' button.")
        
        # 2. AUTOMATED TITLE PASTE (Uses XPATH)
        title_input = wait.until(
            EC.presence_of_element_located((By.XPATH, ADD_POST_TITLE_INPUT_XPATH))
        )
        # Use JS paste for title for speed
        js_paste_value(driver, title_input, car_data.get("Title", "."))
        print(f"✅ Successfully FAST pasted title: **{car_data.get('Title', '.')}**")
        
        # 3. SEQUENTIAL CATEGORY SELECTION (AUTOMATED - Uses CSS Selectors)
        
        # 3a. Select Main Category (Vehicles)
        main_category_dropdown = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, MAIN_CATEGORY_DROPDOWN_XPATH))
        )
        Select(main_category_dropdown).select_by_value(CATEGORY_OPTION_VALUE_1)
        print(f"✅ Selected Main Category option: **{CATEGORY_OPTION_VALUE_1}** (Vehicles).")
        
        # 3b. Select Sub-Category (Parts)
        print(f"⏳ Waiting for Sub-Category dropdown to load...")
        sub_category_dropdown = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, SUB_CATEGORY_DROPDOWN_XPATH))
        )
        Select(sub_category_dropdown).select_by_value(SUB_CATEGORY_VALUE_2) 
        print(f"✅ Selected Sub-Category option: **{SUB_CATEGORY_VALUE_2}** (Parts).")
        
        # 3c. Select Trim/Edition Dropdown Value
        print(f"⏳ Waiting for Trim/Edition dropdown to load...")
        trim_edition_dropdown = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, TRIM_EDITION_DROPDOWN_XPATH))
        )
        Select(trim_edition_dropdown).select_by_value(TRIM_EDITION_SELECT_VALUE_3) 
        print(f"✅ Selected Trim/Edition option: **{TRIM_EDITION_SELECT_VALUE_3}**.")

        # ==========================================================
        # ⭐ CRITICAL STABILITY FIX: WAIT FOR FORM FIELDS TO LOAD ⭐
        print("⏳ Waiting for Asking Price field to confirm full form load...")
        wait.until(
            EC.presence_of_element_located((By.XPATH, FIELD_PASTE_MAP['Asking Price']))
        )
        driver.execute_script("window.scrollTo(0, 0);") 
        print("➡️ Scrolled to top of the form.")
        # ==========================================================
        
        # ==========================================================
        # ⭐ STEP 4: BULK FAST PASTE (Kilometer to TAG_ID_VALUE with Description) ⭐
        # ==========================================================
        print("\n" + "="*60)
        print("STARTING BULK FAST PASTE: Kilometer → TAG_ID_VALUE (including Description)")
        print("="*60)
        
        pasted_count = 0
        fields_to_paste = FIELD_PASTE_MAP.copy() 
        paste_wait = WebDriverWait(driver, 5) 
        
        # 4a. Paste all fields from FIELD_PASTE_MAP (Kilometer through all fields)
        for field_label, target_xpath in fields_to_paste.items():
            
            # SKIP the safety_rating field if it's causing issues
            if field_label == 'safety_rating':
                print(f"    ⚠️ Skipping 'safety_rating' field as it may not exist on this form.")
                continue
                
            scraped_value = car_data.get(field_label, '.')
            cleaned_value = clean_field_value(field_label, scraped_value)
            
            # Clean up empty strings/N/A to the default dot
            if cleaned_value == 'N/A' or cleaned_value is None or (isinstance(cleaned_value, str) and not cleaned_value.strip()):
                cleaned_value = '.'
            
            # --- Start Pasting Attempt ---
            try:
                input_field = paste_wait.until(
                    EC.presence_of_element_located((By.XPATH, target_xpath))
                )
                
                element_tag = input_field.tag_name.lower()
                
                if element_tag == 'select':
                    # Dropdowns MUST use Select class for proper change events
                    if cleaned_value == '.' or cleaned_value == '-1':
                        Select(input_field).select_by_index(1)  # Select first option
                    else:
                        try:
                            Select(input_field).select_by_value(cleaned_value)
                        except:
                            try:
                                Select(input_field).select_by_visible_text(cleaned_value)
                            except:
                                print(f"    ⚠️ {field_label}: Could not select value '{cleaned_value}'")
                    pasted_count += 1
                    print(f"    -> Pasted (Select) '{field_label}': **{cleaned_value}** at {target_xpath}")
                
                elif element_tag == 'input' or element_tag == 'textarea':
                    # Use FAST JS injection
                    js_paste_value(driver, input_field, cleaned_value)
                    pasted_count += 1
                    
                    display_value = cleaned_value[:30] + '...' if len(cleaned_value) > 30 else cleaned_value
                    print(f"    -> Pasted (Input - JS) '{field_label}': **{display_value}** at {target_xpath}")

                else:
                     print(f"    ❌ ERROR pasting '{field_label}' at {target_xpath}: Element is a **{element_tag.upper()}**, not an input/select/textarea.")
                    
            except Exception as paste_e:
                print(f"    ❌ CRITICAL ERROR pasting '{field_label}' at {target_xpath}: {type(paste_e).__name__} - {paste_e}")
        
        # 4b. Select Currency (Dropdown)
        try:
            currency_dropdown = wait.until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, CURRENCY_DROPDOWN_CSS))
            )
            Select(currency_dropdown).select_by_value(CURRENCY_VALUE) 
            print(f"    -> ✅ Selected Currency (select#currency) value: **{CURRENCY_VALUE}** (TK).")
            pasted_count += 1
        except Exception as e:
             print(f"    ❌ ERROR selecting Currency (select#currency): {e}")

        # 4c. Select Tag ID (Dropdown)
        try:
            tag_id_dropdown = wait.until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, TAG_ID_DROPDOWN_CSS))
            )
            Select(tag_id_dropdown).select_by_value(TAG_ID_VALUE) 
            print(f"    -> ✅ Selected Tag ID (select#tagid) value: **{TAG_ID_VALUE}**.")
            pasted_count += 1
        except Exception as e:
             print(f"    ❌ ERROR selecting Tag ID (select#tagid): {e}")

        print(f"✅ Finished bulk field paste. **{pasted_count}** fields/metadata set in this section.")
        print("="*60)
        
        # ==========================================================
        # ⭐ STEP 5: PASTE DESCRIPTION TOGETHER WITH FIELDS ⭐
        # ==========================================================
        print("\n" + "="*60)
        print("PASTING DESCRIPTION (Together with fields)")
        print("="*60)
        
        driver.execute_script("window.scrollTo(0, 0);") 
        
        # Use the already extracted complete description if available, otherwise use the regular description
        description_text = car_data.get('Complete Description', '.')
        if description_text == '.':
            description_text = car_data.get('Description', '.')
        
        # If still empty, use all page content
        if description_text == '.' and car_data.get("All Page Content", ".") != ".":
            description_text = car_data["All Page Content"]
        
        print(f"📝 Description length to paste: {len(description_text)} characters")
        
        # Uses the FAST INNERHTML injection
        paste_description_in_tinymce(driver, description_text) 
        print("✅ Description pasted together with fields")
        print("="*60)
        
        # ==========================================================
        # ⭐ STEP 6: IMAGE UPLOAD WITH 10-SECOND WAIT ⭐
        # ==========================================================
        print("\n" + "="*60)
        print("STARTING IMAGE UPLOAD (10-second wait)")
        print("="*60)
        
        upload_images_to_target(driver, wait, local_image_paths)
        print("-" * 30)

        # ⭐ 10-SECOND WAIT FOR IMAGE PROCESSING AS REQUESTED ⭐
        print("⏳ **WAITING 10 SECONDS** for image files to process on the server...")
        time.sleep(10)
        print("✅ Image processing wait complete.")
        print("="*60)
        
        # ==========================================================
        # ⭐ STEP 7: SAME OTHER FUNCTIONS (Location/Privacy) ⭐
        # ==========================================================
        print("\n" + "="*60)
        print("STARTING LOCATION/PRIVACY OPERATIONS")
        print("="*60)
        
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);") # Scroll to bottom 
        
        # 7a. Paste Location Address (Textarea) - Uses fast JS
        location_address_text = car_data.get('Seller located in', '.')
        paste_location_address(driver, wait, location_address_text)
            
        # 7b. Select Location Dropdown
        select_location_dropdown(driver, wait) 
        
        # 7c. Click Privacy Button
        click_privacy_button(driver, wait)
        
        print("✅ Location/Privacy operations complete")
        print("="*60)
        
        # ==========================================================
        # ⭐ STEP 8: FINAL SUBMIT ⭐
        # ==========================================================
        print("\n" + "="*60)
        print("FINAL SUBMIT")
        print("="*60)
        
        click_final_submit(driver, wait) 

        # ⭐ FINAL PAUSE FOR SUBMISSION
        print("⏳ Waiting 3 seconds after submission...")
        time.sleep(3)
        
        print("\n" + "=" * 60)
        print("✅ **AD POSTED:** Post submission complete.")
        print("=" * 60)
        
        return True

    except Exception as e:
        print(f"🛑 CRITICAL ERROR in fast_paste_trademe_data: {e}")
        import traceback
        traceback.print_exc()
        return False

# ====================================================================
# --- TAB MANAGEMENT FUNCTIONS ---
# ====================================================================

def cleanup_and_switch_to_original(driver, detail_window, original_window):
    """
    Handles the closing of Tab 2 and switching focus to the List Page (Tab 1).
    Tab 3 (Target Site) remains open on the submission result page.
    """
    print("\n🧹 Attempting to close Tab 2 and switch focus to List Page (Tab 1)...")
    
    # 1. Close TradeMe detail tab (Tab 2)
    try:
        driver.switch_to.window(detail_window)
        driver.close()
        print("    -> Closed TradeMe Detail tab (Tab 2).")
    except Exception:
        pass
    
    # 2. Switch back to the ORIGINAL List Page (Tab 1)
    try:
        driver.switch_to.window(original_window)
        # We do *not* reload here, as we need the link elements to remain intact
        print("    -> ✅ Switched focus back to List Page (Tab 1).")
    except Exception as e:
        print(f"    -> 🛑 CRITICAL WARNING: Could not switch back to Tab 1. Session might be corrupted. Error: {e}")
        
    print("=" * 60)

def check_search_result_and_take_action(driver, detail_window, original_window, target_window, ad_title, car_data, local_image_paths):
    """
    1. Checks for duplication.
    2. If NOT duplicate, opens Add Post form, pastes fields, and uploads images.
    """
    driver.switch_to.window(target_window)
    
    print("\n" + "=" * 60)
    print("Checking for search results table (Tab 3)...")
    
    short_wait = WebDriverWait(driver, 5) 
    global_wait = WebDriverWait(driver, 10) 
    
    try:
        # Check for duplicate
        short_wait.until(
            EC.presence_of_element_located((By.XPATH, SEARCH_RESULTS_TABLE_XPATH))
        )
        
        # --- PATH 1: DUPLICATE FOUND ---
        print("✅ Search results table found. Ad is likely a **DUPLICATE**. No further action needed on Tab 3.")
        
        # ACTION: Close Tab 2 and switch to Tab 1. Tab 3 stays on the search result page.
        cleanup_and_switch_to_original(driver, detail_window, original_window)
        
        return False

    except (TimeoutException, NoSuchElementException):
        # --- PATH 2: NO DUPLICATE FOUND (Proceed to Add Post) ---
        print(f"❌ Search results table ({SEARCH_RESULTS_TABLE_XPATH}) NOT found. Opening Add Post form...")
        
        try:
            # Use the fast pasting function
            form_filled = fast_paste_trademe_data(driver, global_wait, car_data, local_image_paths)
            
            if form_filled:
                # ACTION: Close Tab 2 and switch focus to Tab 1. Tab 3 is now on the submission result page.
                cleanup_and_switch_to_original(driver, detail_window, original_window) 
                
                print("\n" + "➡️" * 15)
                print(f"    **AD POSTED:** Post submission complete.")
                print(f"    **Browser Focus:** Switching back to List Page (Tab 1) to continue the loop.")
                print("➡️" * 15)
                
                return True
            else:
                return False

        except Exception as e:
            print(f"🛑 CRITICAL ERROR: Could not complete Add Post automation steps. Error: {e}")
            
            # Clean up and switch to Tab 1 (Original)
            cleanup_and_switch_to_original(driver, detail_window, original_window) 
            
            return False

# ====================================================================
# --- DATA QUALITY CHECK ---
# ====================================================================

CRITICAL_FIELDS = [
    'Title', 'Kilometer', 'Fuel', 'Engine CC', 'Body Type', 
    'Transmission', 'Year', 'Asking Price', 'Description'
]

def check_data_quality(car_data):
    """
    Check if car data has enough valid fields to proceed.
    Skip the ad if:
    1. It's an auction (already checked in extract_car_data)
    2. Number of missing critical fields (dot_count) is > 5
    """
    dot_count = 0
    
    print("\n🔎 Starting Data Quality Check...")
    
    # Check all fields in the critical list
    for field in CRITICAL_FIELDS:
        value = car_data.get(field, '.')
        if value == '.' or value == 'N/A': 
            dot_count += 1
    
    # Check if we must skip the ad (dot_count > 5) - CHANGED FROM >2 to >5
    if dot_count > 5:
        print(f"🛑 **QUALITY FAIL:** Found **{dot_count}** missing critical fields (> 5 limit). Skipping this ad.")
        return False
    
    print(f"✅ **QUALITY PASS:** Found only {dot_count} missing critical fields. Proceeding to post.")
    return True

# ====================================================================
# --- MAIN WORKFLOW ---
# ====================================================================

def main_workflow():
    """Main workflow to extract from TradeMe and post to target site"""
    print("🚀 STARTING TRADEME AUTOMATION WORKFLOW")
    print("="*60)
    
    # Setup download directory
    setup_download_directory()
    
    # Initialize driver
    edge_options = EdgeOptions()
    edge_options.add_argument(f"user-data-dir={USER_DATA_DIR}")
    edge_options.add_argument(f"profile-directory={PROFILE_NAME}")
    edge_options.add_experimental_option("detach", True)
    edge_options.add_argument("--start-maximized")
    
    try:
        driver = webdriver.Edge(service=Service(EDGE_DRIVER_PATH), options=edge_options)
    except Exception as e:
        print(f"❌ Error initializing WebDriver: {e}")
        sys.exit(1)
    
    try:
        # 1. Setup Tabs
        print(f"\nNavigating to list page: {LIST_PAGE_URL}")
        driver.get(LIST_PAGE_URL) 
        wait = WebDriverWait(driver, 10)
        original_window = driver.current_window_handle # Tab 1 (List Page)
        target_window = None # Tab 3 (Target Site)
        
        page_counter = 1
        
        # --- Outer Loop for multiple ads ---
        while True:
            
            print("\n" + "*" * 70)
            print(f"*** PROCESSING PAGE {page_counter} ***")
            print("*" * 70)

            # Ensure we are on the List Page handle
            driver.switch_to.window(original_window)
            
            # 2. Get Ad Links for the Current Page
            try:
                # Wait for list elements to ensure the page is loaded
                listings = wait.until(EC.presence_of_all_elements_located(
                    (By.XPATH, "//a[contains(@href, '/listing/')]")))
                
                all_ad_links = []
                seen_links = set()
                for link_element in listings:
                    try:
                        link_href = link_element.get_attribute('href')
                    except StaleElementReferenceException:
                        continue 
                        
                    if link_href and link_href not in seen_links:
                        all_ad_links.append(link_href)
                        seen_links.add(link_href)
                
                number_of_items = len(all_ad_links)
                
                if number_of_items == 0:
                    print("No ads found on the current page.")
                    break
                    
                print(f"Found {number_of_items} unique ad links on Page {page_counter}.")
                
            except TimeoutException:
                print("⚠️ No ad elements found on the current page after loading. Ending process.")
                break 
            
            # --- Inner Ad Processing Loop (Handles all ads on the current page) ---
            for i, link_href in enumerate(all_ad_links):
                
                start_time = time.time()
                
                print(f"\n" + "="*70)
                print(f"**PAGE {page_counter} | PROCESSING AD {i + 1} of {number_of_items}:** {link_href[:80]}...")
                print("="*70)
                
                # --- A. Open Ad Detail Page (Tab 2) and Scrape ---
                driver.switch_to.window(original_window)
                driver.execute_script("window.open('');")
                detail_window = driver.window_handles[-1] # Tab 2
                driver.switch_to.window(detail_window)
                driver.get(link_href)
                print("✅ Successfully navigated to ad detail page (Tab 2).")

                # Extract all data
                car_data = extract_car_data(driver)
                car_data["Source Link"] = link_href
                
                # Check if it's an auction (already handled in extract_car_data)
                if car_data.get("is_auction", False):
                    print("\n⚠️ Auction listing - skipping form fill")
                    # Close Tab 2 and continue to next ad
                    driver.close()
                    driver.switch_to.window(original_window)
                    continue
                
                # Check data quality (now checks for dot_count > 5)
                if not check_data_quality(car_data):
                    # Close Tab 2 and continue to next ad
                    driver.close()
                    driver.switch_to.window(original_window)
                    continue
                
                # Download images
                local_image_paths = download_images(car_data.get("images", []))
                
                # --- B. Open/Switch to Target URL (Tab 3) ---
                if target_window is None or target_window not in driver.window_handles:
                    driver.switch_to.window(original_window)
                    driver.execute_script("window.open('');")
                    target_window = driver.window_handles[-1] # Tab 3
                    driver.switch_to.window(target_window)
                    driver.get(TARGET_URL)
                    print(f"\n✅ Navigated to Target URL (Tab 3): **{TARGET_URL}**")
                else:
                    driver.switch_to.window(target_window)
                    print(f"\n✅ Switched back to Target URL (Tab 3) for processing.")

                try:
                    wait.until(EC.presence_of_element_located((By.XPATH, SEARCH_INPUT_XPATH)))
                    print("✅ Confirmed Tab 3 is loaded and ready for search operation.")
                except TimeoutException:
                    print("🛑 CRITICAL ERROR: Target URL (Tab 3) failed to load or search input not found. Skipping ad.")
                    try: 
                        driver.switch_to.window(detail_window)
                        driver.close()
                    except Exception: 
                        pass
                    driver.switch_to.window(original_window)
                    continue

                # Inject Title and Search (Tab 3 is active)
                inject_title_into_search_field(driver, wait, car_data['Title']) 
                
                # CONDITIONAL CHECK, ACTION, CLOSE TAB 2, AND ENSURE FOCUS ON TAB 1
                check_search_result_and_take_action(driver, detail_window, original_window, 
                                                  target_window, car_data['Title'], car_data, local_image_paths)
                
                end_time = time.time()
                elapsed_time = end_time - start_time
                
                print("\n" + "="*50)
                print("    ✅ Data Extracted and Processed:")
                print(f"**Ad Title:** {car_data['Title']}")
                print(f"**Description Length:** **{len(car_data.get('Description', ''))} characters**")
                print(f"**Complete Description Length:** **{len(car_data.get('Complete Description', ''))} characters**")
                print(f"**Total Time:** **{elapsed_time:.2f} seconds**")
                print(f"**Images:** **{len(local_image_paths)} local images prepared.**")
                print("="*50)
                
                # Automatic continuation
                if i < len(all_ad_links) - 1:
                    print("\n" + "➡️" * 20)
                    print("    **AUTOMATIC CONTINUATION:** Moving to next ad automatically...")
                    print("➡️" * 20)
                    time.sleep(3)  # Brief pause between ads

            # After processing all ads on the current page
            print("\n" + "="*70)
            print(f"✅ Finished processing all ads on Page {page_counter}.")
            print("="*70)
            
            # Automatic page continuation
            print("\n" + "➡️" * 20)
            print("    **AUTOMATIC CONTINUATION:** Attempting to load next page...")
            print("➡️" * 20)
            time.sleep(3)
            
            # Try to find and click "Next" button
            try:
                next_button = driver.find_element(By.XPATH, "//a[contains(@aria-label, 'Next page')]")
                next_button.click()
                print("✅ Clicked Next Page button.")
                time.sleep(3)  # Wait for page to load
                page_counter += 1
            except:
                print("❌ No Next Page button found or could not click it.")
                break
            
    except Exception as e:
        print(f"\n❌ WORKFLOW ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        print("\n" + "="*60)
        print("📋 Workflow Complete - All tabs are open for review:")
        print("  • Tab 1: TradeMe listings (all ads)")
        print("  • Tab 3: Target form (last submission)")
        print("="*60)
        print("\n💡 You can now:")
        print("  1. Review the filled form")
        print("  2. Switch to other tabs if needed")
        print("  3. Close the browser when done")
        print("="*60)
        print("\n✅ Automation complete. Browser will remain open for review.")
        print("="*60)

# ====================================================================
# --- RUN WORKFLOW ---
# ====================================================================
if __name__ == "__main__":
    main_workflow()