#!/usr/bin/env python3
"""
Research Workflow for Deep Research Pipeline.

This script implements the main workflow for processing company research:
1. Reads input CSV files from inputs/ folder
2. Manages output CSV as a database in outputs/ folder  
3. Finds URLs using URL finder when missing
4. Generates research reports with 30-day duplicate checking
5. Saves reports to GCS with OUTCOMES prefix
6. Processes in batches for resilience
"""

import asyncio
import logging
import os
import sys
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import re

# Add the project to Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "deep_research"))

# Import our modules
try:
    from deep_research.agents.url_finder import find_company_url, search_database_for_url
    from deep_research.agents.research_agent import process_url, extract_company_name
    from deep_research.utils.logging_config import get_workflow_logger
except ImportError:
    # Fallback imports for direct execution
    sys.path.append(str(Path(__file__).parent.parent / "src" / "deep_research" / "agents"))
    sys.path.append(str(Path(__file__).parent.parent / "src" / "deep_research" / "utils"))
    
    from deep_research.agents.url_finder import find_company_url, search_database_for_url
    from deep_research.agents.research_agent import process_url, extract_company_name
    try:
        from deep_research.utils.logging_config import get_workflow_logger
    except ImportError:
        import logging
        def get_workflow_logger():
            return logging.getLogger(__name__)

# Set up logger
try:
    logger = get_workflow_logger()
except:
    # Fallback logging setup
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
logger = logging.getLogger(__name__)


class ResearchWorkflow:
    """Main workflow class for processing company research with CSV database management."""
    
    def __init__(self):
        """Initialize the research workflow."""
        print("🔧 Starting ResearchWorkflow initialization...")
        self.logger = logger
        print("🔧 Logger set up")
        
        self.inputs_dir = Path("inputs")
        self.outputs_dir = Path("outputs")
        print("🔧 Paths configured")
        
        # Ensure directories exist
        self.inputs_dir.mkdir(exist_ok=True)
        self.outputs_dir.mkdir(exist_ok=True)
        print("🔧 Directories created")
        
        # Batch processing settings
        self.batch_size = 10  # Process 10 companies at a time
        self.max_retries = 3
        print("🔧 Settings configured")
        
        self.logger.info("✅ ResearchWorkflow initialized")
        print("🔧 ResearchWorkflow initialization complete!")
    
    def sanitize_filename(self, filename: str, max_length: int = 200) -> str:
        """Sanitize a filename by removing invalid characters and truncating length."""
        if not filename or not str(filename).strip():
            return "untitled"
        
        # Convert to string and strip whitespace
        filename = str(filename).strip()
        
        # Remove or replace invalid characters
        # Windows invalid characters: < > : " | ? * \ /
        # Also remove control characters and other problematic chars
        invalid_chars = r'[<>:"|?*\\/\x00-\x1f\x7f()&%$#@!+=\[\]{}]'
        sanitized = re.sub(invalid_chars, "_", filename)
        
        # Replace multiple spaces or underscores with single underscore
        sanitized = re.sub(r'[\s_]+', "_", sanitized)
        
        # Remove leading/trailing whitespace, dots, and underscores
        sanitized = sanitized.strip(" ._")
        
        # Truncate to max length
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length].rstrip("_")
        
        # Ensure filename is not empty and doesn't end with underscore
        if not sanitized:
            return "untitled"
        
        # Remove trailing underscore if present
        sanitized = sanitized.rstrip("_")
        
        # Ensure we still have content after cleanup
        if not sanitized:
            return "untitled"
        
        return sanitized
    
    def find_latest_input_file(self) -> Optional[Path]:
        """Find the most recent input CSV file."""
        csv_files = list(self.inputs_dir.glob("*.csv"))
        if not csv_files:
            self.logger.error(f"No CSV files found in {self.inputs_dir}")
            return None
        
        # Sort by modification time, most recent first
        csv_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        latest_file = csv_files[0]
        
        self.logger.info(f"Found latest input file: {latest_file}")
        return latest_file
    
    def get_output_filename(self, input_filename: str) -> str:
        """Generate output filename based on input filename, reusing existing if found."""
        # Extract base name without extension
        base_name = Path(input_filename).stem
        
        # First, check for existing output files for this input
        existing_files = list(self.outputs_dir.glob(f"research_results_{base_name}_*.csv"))
        
        if existing_files:
            # Use the most recent existing file to resume progress
            latest_file = max(existing_files, key=lambda f: f.stat().st_mtime)
            self.logger.info(f"🔄 Found existing database to resume: {latest_file.name}")
            return latest_file.name
        else:
            # Create new file only if none exist
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            new_filename = f"research_results_{base_name}_{timestamp}.csv"
            self.logger.info(f"📝 Creating new database: {new_filename}")
            return new_filename
    
    def load_or_create_output_database(self, input_file: Path) -> Tuple[pd.DataFrame, Path]:
        """
        Load existing output database or create new one based on input file.
        
        Returns:
            Tuple of (output_dataframe, output_file_path)
        """
        # Generate output filename
        self.logger.info("🔍 Generating output filename...")
        output_filename = self.get_output_filename(input_file.name)
        output_file = self.outputs_dir / output_filename
        self.logger.info(f"📋 Output file: {output_file}")
        
        # Check if output file already exists
        if output_file.exists():
            self.logger.info(f"📖 Loading existing output database: {output_file}")
            output_df = pd.read_csv(output_file)
            self.logger.info(f"✅ Loaded existing database with {len(output_df)} rows")
        else:
            # Create new output database based on input file
            self.logger.info(f"📝 Creating new output database: {output_file}")
            
            # Load input file
            self.logger.info(f"📊 Loading input CSV: {input_file} ({input_file.stat().st_size / 1024 / 1024:.1f}MB)")
            input_df = pd.read_csv(input_file)
            self.logger.info(f"✅ Loaded input file with {len(input_df)} rows and {len(input_df.columns)} columns")
            
            # Create output dataframe with input columns plus new ones
            output_df = input_df.copy()
            
            # Add the three new required columns only if they don't exist
            if 'website' not in output_df.columns:
                output_df['website'] = ''  # URL column
            if 'research_report' not in output_df.columns:
                output_df['research_report'] = ''  # Research report column  
            if 'date_generated' not in output_df.columns:
                output_df['date_generated'] = ''  # Date generated column
            
            # Save initial database
            output_df.to_csv(output_file, index=False)
        
        return output_df, output_file
    
    def check_recent_research(self, row: pd.Series, days_threshold: int = 30) -> bool:
        """
        Check if a research report was generated within the last N days.

        Args:
            row: DataFrame row to check
            days_threshold: Number of days to check (default 30)

        Returns:
            True if recent research exists, False otherwise
        """
        if pd.isna(row.get('date_generated')) or row.get('date_generated') == '':
            return False
        
        if pd.isna(row.get('research_report')) or row.get('research_report') == '':
            return False
        
        try:
            # Parse the date
            date_generated = pd.to_datetime(row['date_generated'])
            cutoff_date = datetime.now() - timedelta(days=days_threshold)
            
            return date_generated >= cutoff_date
        except (ValueError, TypeError):
            # If date parsing fails, assume no recent research
            return False
    
    async def process_research_batch(self, batch_df: pd.DataFrame, output_file: Path) -> List[Dict[str, Any]]:
        """
        Process a batch of companies for research.

        Args:
            batch_df: Batch of companies to process
            output_file: Path to save updates

        Returns:
            List of processing results
        """
        results = []
        
        for idx, row in batch_df.iterrows():
            try:
                # Get company information
                company_name = None
                for col in ['company_name', 'SAVM_NAME_WITH_ID', 'name', 'Company']:
                    if col in row and pd.notna(row[col]) and str(row[col]).strip():
                        company_name = str(row[col]).strip()
                        break
                
                if not company_name:
                    self.logger.warning(f"No company name found for row {idx}")
                    results.append({
                        'index': idx,
                        'success': False,
                        'error': 'No company name found'
                    })
                    continue
                
                url = row.get('website', '').strip()
                if not url or url == '.':
                    self.logger.info(f"🔍 Finding URL for {company_name} (missing from data)")
                    try:
                        # Use URL finder to get the URL
                        from deep_research.agents.url_finder import find_company_url
                        url = await find_company_url(company_name)
                        
                        if url:
                            self.logger.info(f"✅ Found URL for {company_name}: {url}")
                            # Update the database immediately with the found URL
                            current_df = pd.read_csv(output_file)
                            current_df.at[idx, 'website'] = url
                            current_df.to_csv(output_file, index=False)
                            self.logger.info(f"💾 Updated URL in database for {company_name}")
                        else:
                            log_url_failed(company_name, "No search results")
                            results.append({
                                'index': idx,
                                'success': False,
                                'error': 'No URL found after search'
                            })
                            continue
                    except Exception as e:
                        self.logger.error(f"Error finding URL for {company_name}: {str(e)}")
                        results.append({
                            'index': idx,
                            'success': False,
                            'error': f'URL finding error: {str(e)}'
                        })
                        continue
                
                self.logger.info(f"Processing research for: {company_name}")
                
                # Create metadata dictionary from row
                metadata = {}
                for col in row.index:
                    if pd.notna(row[col]) and col not in ['website', 'research_report', 'date_generated']:
                        metadata[col] = row[col]
                
                # Create unique filename incorporating SAVM_ID for guaranteed uniqueness
                savm_id = str(row.get('SAVM_ID', f'ROW_{idx}'))
                savm_name_with_id = str(row.get('SAVM_NAME_WITH_ID', company_name))
                unique_filename = f"{savm_name_with_id}_SAVM_{savm_id}"
                sanitized_name = self.sanitize_filename(unique_filename)
                self.logger.info(f"🏷️ Unique filename for '{company_name}' → '{sanitized_name}' (SAVM_ID: {savm_id})")
                
                # Add sanitized name to metadata for filename generation
                metadata['sanitized_filename'] = sanitized_name
                
                # Process the URL with website-grounded research (no template override)
                result = await process_url(
                    url=url,
                    customer_name=sanitized_name,  # Use sanitized name
                    customer_metadata=metadata
                )
                
                if result and result.get('success', False):
                    # Update the database with research results
                    research_content = result.get('research_content', 'Research completed')
                    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    
                    # Read the current output file to get latest data
                    current_df = pd.read_csv(output_file)
                    current_df.at[idx, 'research_report'] = research_content
                    current_df.at[idx, 'date_generated'] = current_time
                    
                    # Save immediately
                    current_df.to_csv(output_file, index=False)
                    
                    self.logger.info(f"✅ Research completed for {company_name}")
                    results.append({
                        'index': idx,
                        'success': True,
                        'company_name': company_name,
                        'file_paths': result.get('file_paths', {})
                    })
                else:
                    error_msg = result.get('error', 'Unknown error') if result else 'No result returned'
                    self.logger.error(f"❌ Research failed for {company_name}: {error_msg}")
                    results.append({
                        'index': idx,
                        'success': False,
                        'error': error_msg,
                        'company_name': company_name
                    })

            except Exception as e:
                self.logger.error(f"Error processing row {idx}: {str(e)}")
                results.append({
                    'index': idx,
                    'success': False,
                    'error': str(e)
                })
                continue
        
        return results

    async def process_research_by_csav(self, output_df: pd.DataFrame, output_file: Path) -> bool:
        """
        Process research by unique CSAV (parent companies) to avoid duplicate research.
        Research each parent company once, then distribute results to all child SAVM records.

        Args:
            output_df: Full dataframe with all records
            output_file: Path to save updates

        Returns:
            True if successful, False otherwise
        """
        try:
            self.logger.info("🏢 Processing research by CSAV (parent companies) to avoid duplicates")
            
            # Step 1: Identify unique CSAVs that need research
            needs_research_mask = (
                # Doesn't have recent research (URL will be found if needed)
                (~output_df.apply(self.check_recent_research, axis=1))
            )
            
            records_needing_research = output_df[needs_research_mask]
            
            if len(records_needing_research) == 0:
                self.logger.info("No records need research (all have recent reports)")
                return True
            
            # Step 2: Group by CSAV to find unique parent companies
            if 'CSAV_UNIQUE_NAME' not in records_needing_research.columns:
                self.logger.error("CSAV_UNIQUE_NAME column not found - falling back to individual processing")
                return False
            
            # Group by CSAV and get representative record for each parent company
            csav_groups = records_needing_research.groupby('CSAV_UNIQUE_NAME')
            
            unique_csavs = []
            for csav_name, group in csav_groups:
                # Use the first record as representative for URL and basic info
                representative_record = group.iloc[0].copy()
                
                # Count how many SAVM records this CSAV represents
                savm_count = len(group)
                savm_ids = group['SAVM_ID'].tolist() if 'SAVM_ID' in group.columns else []
                
                unique_csavs.append({
                    'csav_name': csav_name,
                    'representative_record': representative_record,
                    'savm_count': savm_count,
                    'savm_ids': savm_ids,
                    'affected_indices': group.index.tolist()
                })
            
            self.logger.info(f"📊 Research scope:")
            self.logger.info(f"   Total records needing research: {len(records_needing_research):,}")
            self.logger.info(f"   Unique CSAV parents to research: {len(unique_csavs):,}")
            self.logger.info(f"   Efficiency gain: {len(records_needing_research)/len(unique_csavs):.1f}x reduction")
            
            # Step 3: Process each unique CSAV
            total_processed = 0
            total_successful = 0
            
            for i, csav_info in enumerate(unique_csavs):
                try:
                    csav_name = csav_info['csav_name']
                    rep_record = csav_info['representative_record']
                    savm_count = csav_info['savm_count']
                    affected_indices = csav_info['affected_indices']
                    
                    self.logger.info(f"🔍 Processing CSAV {i+1}/{len(unique_csavs)}: {csav_name}")
                    self.logger.info(f"   Will update {savm_count} SAVM records")
                    
                    # Get URL and company info from representative record
                    url = rep_record.get('website', '')
                    if pd.isna(url):
                        url = ''
                    else:
                        url = str(url).strip()
                        
                    if not url or url == '.':
                        # Get company name for URL finding
                        company_name = rep_record.get('CSAV_NAME', csav_name)
                        self.logger.info(f"🔍 Finding URL for CSAV: {csav_name} ({company_name})")
                        
                        try:
                            # Use URL finder to get the URL
                            from deep_research.agents.url_finder import find_company_url
                            url = await find_company_url(company_name)
                            
                            if url:
                                self.logger.info(f"✅ Found URL for CSAV {csav_name}: {url}")
                                # Update the database immediately with the found URL for all affected records
                                current_df = pd.read_csv(output_file)
                                for idx in affected_indices:
                                    if idx in current_df.index:
                                        current_df.at[idx, 'website'] = url
                                current_df.to_csv(output_file, index=False)
                                self.logger.info(f"💾 Updated URL in database for {len(affected_indices)} SAVM records under CSAV: {csav_name}")
                            else:
                                self.logger.warning(f"❌ Could not find URL for CSAV: {csav_name}")
                                continue
                        except Exception as e:
                            self.logger.error(f"Error finding URL for CSAV {csav_name}: {str(e)}")
                            continue
                
                    # Use CSAV name for research (the parent company)
                    company_name = rep_record.get('CSAV_NAME', csav_name)
                    
                    # Create metadata from representative record
                    metadata = {}
                    for col in rep_record.index:
                        if pd.notna(rep_record[col]) and col not in ['website', 'research_report', 'date_generated']:
                            metadata[col] = rep_record[col]
                    
                    # Add CSAV-specific metadata
                    metadata['csav_unique_name'] = csav_name
                    metadata['savm_count'] = savm_count
                    metadata['is_parent_research'] = True
                    
                    # Create sanitized filename for the parent company
                    sanitized_name = self.sanitize_filename(company_name)
                    metadata['sanitized_filename'] = sanitized_name
                    
                    self.logger.info(f"🌐 Researching parent company: {company_name}")
                    
                    # Process the parent company research
                    result = await process_url(
                        url=url,
                        customer_name=sanitized_name,
                        customer_metadata=metadata
                    )
                    
                    if result and result.get('success', False):
                        # Research successful - distribute to all SAVM records
                        research_content = result.get('research_content', 'Research completed')
                        parent_file_paths = result.get('file_paths', {})
                        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        
                        # Read current data and update all affected SAVM records
                        current_df = pd.read_csv(output_file)
                        
                        # Generate individual GCS files for each child SAVM record
                        self.logger.info(f"📁 Creating individual GCS files for {savm_count} child SAVM records...")
                        
                        updated_count = 0
                        for idx in affected_indices:
                            if idx in current_df.index:
                                # Get individual SAVM record info for unique file naming
                                child_record = current_df.iloc[idx]
                                
                                # Create unique filename for this SAVM record using SAVM_ID for guaranteed uniqueness
                                savm_id = str(child_record.get('SAVM_ID', f'ROW_{idx}'))
                                savm_name_with_id = str(child_record.get('SAVM_NAME_WITH_ID', child_record.get('SAVM_NAME', 'Unknown')))
                                
                                # Ensure filename is completely unique by using SAVM_NAME_WITH_ID + SAVM_ID
                                # This guarantees uniqueness: "OPENAI-BOUNTY ACCOUNT (283712080)_SAVM_283712080"
                                unique_filename = f"{savm_name_with_id}_SAVM_{savm_id}"
                                child_sanitized_name = self.sanitize_filename(unique_filename)
                                
                                self.logger.info(f"🏷️ Child record {idx}: '{savm_name_with_id}' → '{child_sanitized_name}' (SAVM_ID: {savm_id})")
                                
                                # Create child-specific metadata
                                child_metadata = {}
                                for col in child_record.index:
                                    if pd.notna(child_record[col]) and col not in ['website', 'research_report', 'date_generated']:
                                        child_metadata[col] = child_record[col]
                                
                                child_metadata['csav_unique_name'] = csav_name
                                child_metadata['is_child_record'] = True
                                child_metadata['parent_research'] = True
                                child_metadata['sanitized_filename'] = child_sanitized_name
                                
                                # Generate individual GCS files for this child SAVM record
                                try:
                                    from deep_research.agents.research_agent import save_markdown_report
                                    
                                    child_file_paths = save_markdown_report(
                                        url=url,
                                        content=research_content,
                                        topic=f"Research on {company_name}",
                                        customer_name=child_sanitized_name,  # Unique filename for this child
                                        customer_metadata=child_metadata
                                    )
                                    
                                    if child_file_paths:
                                        self.logger.info(f"✅ Individual GCS files created for {savm_name}")
                                        if 'markdown_gcs_url' in child_file_paths:
                                            self.logger.info(f"   📄 Markdown: {child_file_paths['markdown_gcs_url']}")
                                    else:
                                        self.logger.warning(f"⚠️ GCS upload failed for {savm_name} but research content saved")
                                        
                                except Exception as e:
                                    self.logger.error(f"❌ Failed to create GCS files for {savm_name}: {str(e)}")
                                
                                # Update CSV record with research content
                                current_df.at[idx, 'research_report'] = research_content
                                current_df.at[idx, 'date_generated'] = current_time
                                updated_count += 1
                        
                        # Save CSV with all updates
                        current_df.to_csv(output_file, index=False)
                        
                        self.logger.info(f"✅ Research completed for CSAV: {csav_name}")
                        self.logger.info(f"   📄 Report length: {len(research_content):,} characters")
                        self.logger.info(f"   📊 Updated {updated_count} SAVM records")
                        self.logger.info(f"   📁 Created individual GCS files for {updated_count} child records")
                        
                        total_successful += 1
                    
                    else:
                        error_msg = result.get('error', 'Unknown error') if result else 'No result returned'
                        self.logger.error(f"❌ Research failed for CSAV: {csav_name} - {error_msg}")
                    
                    total_processed += 1
                    
                    # Add delay between research requests
                    if i < len(unique_csavs) - 1:
                        self.logger.info("⏳ Brief pause before next research...")
                        await asyncio.sleep(5)
                        
                except Exception as e:
                    self.logger.error(f"Error processing CSAV {csav_name}: {str(e)}")
                    continue
            
            # Final summary
            self.logger.info(f"🏁 CSAV-based research completed!")
            self.logger.info(f"   Total CSAVs processed: {total_processed}")
            self.logger.info(f"   Successful research: {total_successful}")
            self.logger.info(f"   Success rate: {total_successful/total_processed*100:.1f}%" if total_processed > 0 else "   Success rate: 0%")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error in CSAV-based processing: {str(e)}")
            return False
    
    async def run_research_workflow(self) -> bool:
        """
        Run the complete research workflow.

        Returns:
            True if workflow completed successfully, False otherwise
        """
        try:
            self.logger.info("🚀 Starting research workflow...")
            
            # Step 1: Find latest input file
            self.logger.info("📂 Finding latest input file...")
            input_file = self.find_latest_input_file()
            if not input_file:
                return False
            self.logger.info(f"✅ Found input file: {input_file}")
            
            # Step 2: Load or create output database
            self.logger.info("💾 Loading or creating output database...")
            output_df, output_file = self.load_or_create_output_database(input_file)
            self.logger.info(f"✅ Loaded database with {len(output_df)} records")
            
            # Step 3: Process research by CSAV (parent companies) with integrated URL finding
            # This will find URLs as needed and immediately start research
            success = await self.process_research_by_csav(output_df, output_file)
            
            if not success:
                self.logger.warning("CSAV-based processing failed, falling back to individual processing...")
                
                # Fallback to individual processing
                needs_research_mask = (
                    # Doesn't have recent research (URL will be found if needed)
                    (~output_df.apply(self.check_recent_research, axis=1))
                )
                
                companies_needing_research = output_df[needs_research_mask]
                
                if len(companies_needing_research) == 0:
                    self.logger.info("No companies need research (all have recent reports)")
                    return True
                
                self.logger.info(f"Found {len(companies_needing_research)} companies needing research (URLs will be found as needed)")
                
                # Process companies in batches
                total_processed = 0
                total_successful = 0
                
                for i in range(0, len(companies_needing_research), self.batch_size):
                    batch_end = min(i + self.batch_size, len(companies_needing_research))
                    batch = companies_needing_research.iloc[i:batch_end]
                    
                    self.logger.info(f"Processing batch {i//self.batch_size + 1}: rows {i+1}-{batch_end}")
                    
                    # Process the batch
                    batch_results = await self.process_research_batch(batch, output_file)
                    
                    # Count results
                    batch_successful = sum(1 for r in batch_results if r.get('success', False))
                    total_processed += len(batch_results)
                    total_successful += batch_successful
                    
                    self.logger.info(f"Batch completed: {batch_successful}/{len(batch_results)} successful")
                    
                    # Add delay between batches
                    if batch_end < len(companies_needing_research):
                        self.logger.info("Waiting before next batch...")
                        await asyncio.sleep(10)
                
                # Final summary
                self.logger.info(f"Individual processing completed!")
                self.logger.info(f"Total processed: {total_processed}")
                self.logger.info(f"Total successful: {total_successful}")
                self.logger.info(f"Success rate: {total_successful/total_processed*100:.1f}%")
            
            self.logger.info(f"Output database: {output_file}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Workflow failed: {str(e)}")
            return False
    
async def main():
    """Main entry point for the research workflow."""
    workflow = ResearchWorkflow()
    
    # Run the integrated research workflow (includes URL finding as needed)
    success = await workflow.run_research_workflow()
    
    if success:
        logging.getLogger(__name__).info("✅ Workflow completed successfully!")
        sys.exit(0)
    else:
        logging.getLogger(__name__).error("❌ Workflow failed!")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
