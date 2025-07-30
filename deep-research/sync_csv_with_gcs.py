#!/usr/bin/env python3
"""
Sync CSV database with existing GCS reports.
This script finds research reports in GCS that aren't reflected in the CSV and updates the database.
"""

import os
import sys
import pandas as pd
import re
from datetime import datetime
from pathlib import Path
from google.cloud import storage
from google.oauth2 import service_account

# Add project paths
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

def get_gcs_client():
    """Get Google Cloud Storage client using multiple methods."""
    try:
        # Method 1: Try environment variable for JSON credentials
        gcs_credentials_json = os.getenv("GCS_CREDENTIALS_JSON") or os.getenv("GOOGLE_CLOUD_CREDENTIALS")
        if gcs_credentials_json:
            print("✅ Using GCS credentials from environment variable")
            import json
            credentials_info = json.loads(gcs_credentials_json)
            credentials = service_account.Credentials.from_service_account_info(credentials_info)
            return storage.Client(credentials=credentials, project=credentials_info.get('project_id'))
        
        # Method 2: Try credential file paths
        possible_paths = [
            "src/deep_research/agents/secrets/google-credentials-dev.json",
            os.getenv("GCS_CREDENTIALS_PATH"),
            os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        ]
        
        for path in possible_paths:
            if path and os.path.exists(path):
                print(f"✅ Using GCS credentials from file: {path}")
                credentials = service_account.Credentials.from_service_account_file(path)
                return storage.Client(credentials=credentials)
        
        # Method 3: Try application default credentials
        print("🔄 Trying application default credentials...")
        return storage.Client()
        
    except Exception as e:
        print(f"❌ Error creating GCS client: {e}")
        return None

def list_gcs_reports():
    """List all research reports in GCS."""
    client = get_gcs_client()
    if not client:
        return []
    
    # Get bucket name from env or use default
    bucket_name = os.getenv("GCS_BUCKET_NAME", "sales-ai-dev-outcomes-6f1ce1c")
    folder = "deep-research-reports"
    
    print(f"📡 Scanning GCS bucket: gs://{bucket_name}/{folder}/")
    
    try:
        bucket = client.bucket(bucket_name)
        blobs = bucket.list_blobs(prefix=f"{folder}/")
        
        reports = []
        for blob in blobs:
            if blob.name.endswith('.json'):
                # Extract metadata from filename
                filename = blob.name.split('/')[-1]
                
                # Parse filename for SAVM info
                # Expected format: OUTCOMES_{company}_{timestamp}.json
                savm_match = re.search(r'SAVM_(\d+)', filename)
                timestamp_match = re.search(r'_(\d{8}_\d{6})\.json$', filename)
                
                if savm_match and timestamp_match:
                    savm_id = savm_match.group(1)
                    timestamp_str = timestamp_match.group(1)
                    
                    try:
                        timestamp = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                        
                        reports.append({
                            'gcs_path': blob.name,
                            'savm_id': savm_id,
                            'timestamp': timestamp,
                            'filename': filename
                        })
                    except ValueError:
                        print(f"⚠️  Could not parse timestamp from: {filename}")
        
        print(f"✅ Found {len(reports)} research reports in GCS")
        return reports
        
    except Exception as e:
        print(f"❌ Error listing GCS reports: {e}")
        return []

def download_report_content(gcs_path):
    """Download a report from GCS and extract the content."""
    client = get_gcs_client()
    if not client:
        return None
    
    bucket_name = os.getenv("GCS_BUCKET_NAME", "sales-ai-dev-outcomes-6f1ce1c")
    
    try:
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(gcs_path)
        
        # Download as string and parse JSON
        import json
        json_str = blob.download_as_string()
        report_data = json.loads(json_str)
        
        # Extract the main content from sections
        content = ""
        if 'sections' in report_data:
            for section in report_data['sections']:
                if 'content' in section:
                    content += section['content'] + "\n\n"
        
        return content.strip()
        
    except Exception as e:
        print(f"❌ Error downloading report {gcs_path}: {e}")
        return None

def sync_csv_with_gcs():
    """Main function to sync CSV with GCS reports."""
    print("🔄 Syncing CSV database with GCS reports...")
    
    # Find the output CSV file
    output_file = "outputs/research_results_all_400k_plus_customers_20250723_155740.csv"
    if not os.path.exists(output_file):
        print(f"❌ Output file not found: {output_file}")
        return False
    
    print(f"📊 Loading CSV: {output_file}")
    df = pd.read_csv(output_file)
    print(f"✅ Loaded {len(df):,} rows")
    
    # Get all GCS reports
    gcs_reports = list_gcs_reports()
    if not gcs_reports:
        print("❌ No GCS reports found")
        return False
    
    # Track updates
    updates_made = 0
    
    # Process each GCS report
    for report in gcs_reports:
        savm_id = report['savm_id']
        timestamp = report['timestamp']
        
        # Find matching rows in CSV by SAVM_ID
        matching_rows = df[df['SAVM_ID'].astype(str) == savm_id]
        
        if len(matching_rows) == 0:
            print(f"⚠️  No CSV row found for SAVM_ID: {savm_id}")
            continue
        
        # Check if any matching row already has research
        has_research = False
        for idx, row in matching_rows.iterrows():
            if pd.notna(row.get('research_report', '')) and len(str(row.get('research_report', ''))) > 100:
                has_research = True
                break
        
        if has_research:
            continue  # Already has research, skip
        
        # Download the report content
        print(f"📥 Downloading content for SAVM_ID {savm_id}...")
        content = download_report_content(report['gcs_path'])
        
        if content and len(content) > 100:
            # Update all matching rows
            date_str = timestamp.strftime('%Y-%m-%d %H:%M:%S')
            
            for idx, row in matching_rows.iterrows():
                df.at[idx, 'research_report'] = content
                df.at[idx, 'date_generated'] = date_str
                updates_made += 1
                
                company = row.get('CSAV_UNIQUE_NAME', 'Unknown')
                print(f"✅ Updated {company} (SAVM {savm_id}) - {len(content):,} chars")
        else:
            print(f"⚠️  Could not download content for SAVM_ID {savm_id}")
    
    if updates_made > 0:
        # Save the updated CSV
        print(f"💾 Saving updated CSV with {updates_made} new research entries...")
        df.to_csv(output_file, index=False)
        print(f"✅ CSV updated successfully!")
        
        # Show final stats
        completed = df[df['research_report'].notna() & (df['research_report'].str.len() > 100)]
        print(f"\n📊 Final CSV Stats:")
        print(f"   Total rows: {len(df):,}")
        print(f"   Research completed: {len(completed):,}")
        print(f"   Remaining: {len(df) - len(completed):,}")
        print(f"   Progress: {len(completed)/len(df)*100:.1f}%")
        
        return True
    else:
        print("ℹ️  No updates needed - CSV already in sync with GCS")
        return True

if __name__ == "__main__":
    try:
        success = sync_csv_with_gcs()
        if success:
            print("\n🎉 CSV sync completed successfully!")
        else:
            print("\n❌ CSV sync failed")
            sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1) 