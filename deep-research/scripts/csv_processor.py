"""
CSV Processor for Deep Research Workflow.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

import pandas as pd

logger = logging.getLogger(__name__)


class CSVProcessor:
    """Handles CSV file processing for the research workflow."""

    def __init__(self):
        """Initialize the CSV processor."""
        self.logger = logging.getLogger(__name__)
        self.existing_research: Dict[str, Dict[str, Any]] = {}
        self.existing_websites: Dict[str, str] = {}

    def load_existing_outputs(self, output_files: List[str]) -> None:
        """
        Load existing research outputs to avoid duplicate work.

        Args:
            output_files: List of existing output CSV files to check
        """
        self.existing_research = {}
        self.existing_websites = {}

        for output_file in output_files:
            try:
                if not Path(output_file).exists():
                    continue

                self.logger.info(f"Loading existing outputs from: {output_file}")
                df = pd.read_csv(output_file)

                for _, row in df.iterrows():
                    company_name = row.get("company_name", "").strip()
                    if not company_name:
                        continue

                    # Store existing research data (handle both old and new column formats)
                    self.existing_research[company_name] = {
                        "found_website": row.get("website", row.get("found_website", "")),
                        "research_report_markdown": row.get("report", row.get("research_report_markdown", "")),
                        "research_summary_preview": row.get("research_summary_preview", ""),
                        "sources_list": row.get("sources_list", ""),
                        "confidence_score": row.get("confidence_score", 0.0),
                        "date_generated": row.get("date_generated", ""),
                        "content_length_chars": row.get("content_length_chars", 0),
                        "vertical": row.get("vertical", ""),
                        "headquarters_country": row.get("headquarters_country", ""),
                        "url_confidence": row.get("url_confidence", 0.0),
                    }

                    # Store existing websites (handle both old and new column formats)
                    website = row.get("website", row.get("found_website", "")).strip()
                    if website and website.lower() not in ["", "none", "not found"]:
                        self.existing_websites[company_name] = website

                self.logger.info(
                    f"Loaded {len(self.existing_research)} existing research entries from {output_file}"
                )

            except Exception as e:
                self.logger.warning(f"Failed to load existing outputs from {output_file}: {str(e)}")

    def check_existing_research(self, company_name: str, days_to_skip: int = 30) -> Optional[Dict[str, Any]]:
        """
        Check if research already exists for a company within the specified time window.

        Args:
            company_name: Name of the company to check
            days_to_skip: Number of days to look back for existing research (default: 30)

        Returns:
            Existing research data if found within the time window, None otherwise
        """
        existing = self.existing_research.get(company_name.strip())
        if not existing:
            return None
            
        # Check if the research has a date_generated field
        date_generated_str = existing.get("date_generated", "")
        if not date_generated_str:
            # If no date, treat as old research (skip date check for legacy data)
            self.logger.info(f"No date found for {company_name} - treating as existing research")
            return existing
            
        try:
            # Parse the date_generated field (handles both formats)
            # Format 1: "2025-07-15 10:30:45" (most common)
            # Format 2: "2025-07-15T10:30:45" (ISO format)
            date_str = date_generated_str.strip()
            if 'T' in date_str:
                # ISO format with T separator
                if '.' in date_str:
                    # With microseconds
                    date_generated = datetime.fromisoformat(date_str.split('.')[0])
                else:
                    date_generated = datetime.fromisoformat(date_str)
            else:
                # Space separator format
                date_generated = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
            
            # Check if the research is within the skip window
            cutoff_date = datetime.now() - timedelta(days=days_to_skip)
            
            if date_generated >= cutoff_date:
                days_old = (datetime.now() - date_generated).days
                self.logger.info(f"Found recent research for {company_name} ({days_old} days old, within {days_to_skip}-day window)")
                return existing
            else:
                days_old = (datetime.now() - date_generated).days
                self.logger.info(f"Found old research for {company_name} ({days_old} days old, outside {days_to_skip}-day window) - will regenerate")
                return None
                
        except (ValueError, TypeError) as e:
            # If date parsing fails, log warning and treat as existing (conservative approach)
            self.logger.warning(f"Could not parse date for {company_name}: '{date_generated_str}' - treating as existing research. Error: {e}")
            return existing

    def get_existing_website(self, company_name: str) -> Optional[str]:
        """
        Get existing website for a company if available.

        Args:
            company_name: Name of the company

        Returns:
            Existing website URL if found, None otherwise
        """
        return self.existing_websites.get(company_name.strip())



    def group_accounts_by_company(self, accounts: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Group accounts by company name (CSAV) since research is done per company, not per SAVM ID.
        
        Args:
            accounts: List of account dictionaries
            
        Returns:
            Dictionary mapping company_name to list of account rows sharing that company
        """
        company_groups = {}
        
        for account in accounts:
            company_name = account.get("company_name", "").strip()
            if not company_name:
                continue
                
            if company_name not in company_groups:
                company_groups[company_name] = []
            company_groups[company_name].append(account)
        
        self.logger.info(f"Grouped {len(accounts)} accounts into {len(company_groups)} unique companies")
        for company_name, group in company_groups.items():
            if len(group) > 1:
                self.logger.info(f"  {company_name}: {len(group)} SAVM IDs")
        
        return company_groups

    def get_unique_companies_needing_research(self, accounts: List[Dict[str, Any]], days_to_skip: int = 30) -> List[Dict[str, Any]]:
        """
        Get unique companies that need research (one representative account per company).
        
        Args:
            accounts: List of account dictionaries
            days_to_skip: Number of days to look back for existing research (default: 30)
            
        Returns:
            List of representative accounts for companies needing research
        """
        # Group by company
        company_groups = self.group_accounts_by_company(accounts)
        
        companies_needing_research = []
        
        for company_name, account_group in company_groups.items():
            # Check if research already exists for this company within the skip window
            existing = self.check_existing_research(company_name, days_to_skip=days_to_skip)
            if existing:
                self.logger.info(f"Skipping {company_name} - recent research already exists ({len(account_group)} SAVM IDs)")
                continue
            
            # Use the first account as representative for research
            representative_account = account_group[0].copy()
            
            # Add metadata about all SAVM IDs sharing this company
            representative_account["savm_ids_sharing_company"] = [
                acc.get("account_id", "") for acc in account_group
            ]
            representative_account["total_savm_count"] = len(account_group)
            
            # Add existing website if available
            existing_website = self.get_existing_website(company_name)
            if existing_website:
                representative_account["website"] = existing_website
                self.logger.info(f"Using existing website for {company_name}: {existing_website}")
            
            companies_needing_research.append(representative_account)
        
        self.logger.info(f"Companies needing research: {len(companies_needing_research)} unique companies")
        total_savm_ids = sum(acc["total_savm_count"] for acc in companies_needing_research)
        self.logger.info(f"This represents {total_savm_ids} total SAVM IDs that will receive research")
        
        return companies_needing_research

    def apply_research_to_all_company_rows(
        self, 
        company_groups: Dict[str, List[Dict[str, Any]]], 
        research_results: List[Any]
    ) -> List[Dict[str, Any]]:
        """
        Apply research results to all rows sharing the same company.
        This includes both newly generated research AND existing research for all companies.
        
        Args:
            company_groups: Groups of accounts by company name (ALL input rows)
            research_results: List of research results (one per unique company that needed new research)
            
        Returns:
            List of output rows with research applied to all SAVM IDs (including new accounts)
        """
        output_rows = []
        
        # Create lookup of NEW research by company name
        new_research_by_company = {}
        for research_result in research_results:
            company_name = research_result.company_name
            new_research_by_company[company_name] = research_result
        
        # Apply research to ALL rows (including new accounts for existing companies)
        for company_name, account_group in company_groups.items():
            new_research = new_research_by_company.get(company_name)
            existing_research = self.check_existing_research(company_name)
            
            if new_research:
                # Apply newly generated research to all SAVM IDs for this company
                for account in account_group:
                    output_row = {}
                    if account.get("original_data"):
                        output_row.update(account["original_data"])
                    
                    # Add new research results
                    output_row.update({
                        "report": new_research.research_content.strip(),
                        "website": new_research.found_website or "",
                        "date_generated": new_research.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    })
                    
                    output_rows.append(output_row)
                    
                self.logger.info(f"Applied NEW research for {company_name} to {len(account_group)} SAVM IDs")
                
            elif existing_research:
                # Apply existing research to all SAVM IDs for this company (including new accounts)
                for account in account_group:
                    output_row = {}
                    if account.get("original_data"):
                        output_row.update(account["original_data"])
                    
                    # Add existing research results
                    output_row.update({
                        "report": existing_research.get("research_report_markdown", ""),
                        "website": existing_research.get("found_website", ""),
                        "date_generated": existing_research.get("date_generated", ""),
                    })
                    
                    output_rows.append(output_row)
                    
                self.logger.info(f"Applied EXISTING research for {company_name} to {len(account_group)} SAVM IDs (including any new accounts)")
                
            else:
                # No research found (new company without research) - shouldn't happen in normal flow
                self.logger.warning(f"No research found for {company_name} with {len(account_group)} SAVM IDs")
                
                # Still add the original data without research
                for account in account_group:
                    output_row = {}
                    if account.get("original_data"):
                        output_row.update(account["original_data"])
                    
                    # Add empty research fields
                    output_row.update({
                        "report": "",
                        "website": "",
                        "date_generated": "",
                    })
                    
                    output_rows.append(output_row)
        
        total_new_research = len(research_results)
        companies_with_existing = len([name for name in company_groups.keys() if name not in new_research_by_company and self.check_existing_research(name)])
        
        self.logger.info(f"Generated {len(output_rows)} total output rows:")
        self.logger.info(f"  - {total_new_research} companies with NEW research")
        self.logger.info(f"  - {companies_with_existing} companies with EXISTING research (including new accounts)")
        self.logger.info(f"  - All input rows processed (including new accounts for existing companies)")
        
        return output_rows

    def load_csv_files(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """
        Load CSV files and return account data.

        Args:
            file_paths: List of CSV file paths to load

        Returns:
            List of account dictionaries
        """
        accounts = []

        for file_path in file_paths:
            try:
                self.logger.info(f"Loading CSV file: {file_path}")

                # Load the CSV file
                df = pd.read_csv(file_path)

                # Convert each row to account format
                for _, row in df.iterrows():
                    # Try different column name variations
                    company_name = (
                        row.get("company_name")
                        or row.get("CSAV_NAME")
                        or row.get("Company_Name")
                        or row.get("Company")
                        or ""
                    ).strip()

                    if not company_name:
                        continue

                    account = {
                        "company_name": company_name,
                        "customer_name": row.get(
                            "CUSTOMER_NAME", row.get("CSAV_NAME", company_name)
                        ),
                        "website": "",  # Will be found by URL finder or loaded from existing
                        "account_id": row.get("SAVM_ID", ""),
                        "location": row.get("SAVM_HQ_COUNTRY", row.get("headquarters_country", "")),
                        "industry": row.get(
                            "SCMS_VERTICAL", row.get("vertical", row.get("Vertical", ""))
                        ),
                        "revenue": row.get("BOOKINGS_AVG_FY22_FY24_K", 0),
                        "existing_research": "",  # Will be populated if exists
                        # Store vertical and headquarters info for URL finding
                        "vertical": row.get(
                            "SCMS_VERTICAL", row.get("vertical", row.get("Vertical", ""))
                        ),
                        "headquarters_country": row.get(
                            "SAVM_HQ_COUNTRY", row.get("headquarters_country", "")
                        ),
                        # Keep all original data for the output
                        "original_data": dict(row),
                    }
                    accounts.append(account)

                self.logger.info(f"Loaded {len(df)} accounts from {file_path}")

            except Exception as e:
                self.logger.error(f"Failed to load CSV file {file_path}: {str(e)}")
                raise

        self.logger.info(f"Total accounts loaded: {len(accounts)}")
        return accounts



    def get_default_csv_files(self) -> List[str]:
        """
        Get default CSV files from the news directory.

        Returns:
            List of default CSV file paths
        """
        # Return empty list since we'll provide files explicitly
        return []

    def get_statistics(self, accounts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Get statistics about the processed accounts.

        Args:
            accounts: List of account dictionaries

        Returns:
            Statistics dictionary
        """
        with_websites = len([acc for acc in accounts if acc.get("website", "").strip()])
        with_existing = len([acc for acc in accounts if acc.get("existing_research", "").strip()])

        return {
            "total": len(accounts),
            "with_websites": with_websites,
            "without_websites": len(accounts) - with_websites,
            "with_existing_research": with_existing,
            "without_existing_research": len(accounts) - with_existing,
            "unique_companies": len(set(acc.get("company_name", "") for acc in accounts)),
            "existing_research_loaded": len(self.existing_research),
            "existing_websites_loaded": len(self.existing_websites),
        }

    def save_results_to_csv(self, results: List[Dict[str, Any]], output_path: str) -> None:
        """
        Save research results back to CSV format.

        Args:
            results: List of research results
            output_path: Path to save the results CSV
        """
        try:
            if not results:
                self.logger.warning("No results to save")
                return

            # Convert results to DataFrame
            df = pd.DataFrame(results)

            # Save to CSV
            df.to_csv(output_path, index=False)

            self.logger.info(f"Saved {len(results)} results to {output_path}")

        except Exception as e:
            self.logger.error(f"Failed to save results to {output_path}: {str(e)}")
            raise
