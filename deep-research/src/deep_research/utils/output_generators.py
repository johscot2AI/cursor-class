"""
Output generators for Deep Research reports.

This module provides functionality to generate reports in different formats:
- Markdown (.md)
- JSON (.json)
- Word documents (.docx)
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

try:
    from docx import Document
    from docx.enum.style import WD_STYLE_TYPE
    from docx.shared import Inches
except ImportError:
    Document = None

logger = logging.getLogger(__name__)


class ReportGenerator:
    """Main report generator that coordinates all output formats."""

    def __init__(self):
        """Initialize the report generator."""
        self.markdown_generator = MarkdownGenerator()
        self.json_generator = JSONGenerator()
        self.docx_generator = DocxGenerator()

    async def generate_all_reports(
        self, company_name: str, research_data: str, output_dir: str
    ) -> Dict[str, str]:
        """
        Generate reports in all formats, overwriting any existing files.

        Args:
            company_name: Name of the company
            research_data: Research content in markdown format
            output_dir: Directory to save reports

        Returns:
            Dictionary with file paths for each format
        """
        # Ensure output directory exists
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Clean company name for filenames
        clean_name = self._clean_filename(company_name)

        # Check for existing reports
        md_file = output_path / f"{clean_name}_report.md"
        json_file = output_path / f"{clean_name}_data.json"
        docx_file = output_path / f"{clean_name}_report.docx"

        existing_files = []
        if md_file.exists():
            existing_files.append("markdown")
        if json_file.exists():
            existing_files.append("json")
        if docx_file.exists():
            existing_files.append("docx")

        if existing_files:
            logger.info(
                f"Found existing reports for {company_name}, will overwrite: {', '.join(existing_files)}"
            )
        else:
            logger.info(f"Creating new reports for {company_name}")

        reports = {}

        try:
            # Generate markdown report
            self.markdown_generator.generate_report(research_data, str(md_file))
            reports["markdown"] = str(md_file)

            # Generate JSON report
            self.json_generator.generate_report(
                company_name, research_data, str(json_file)
            )
            reports["json"] = str(json_file)

            # Generate Word document
            self.docx_generator.generate_report(
                company_name, research_data, str(docx_file)
            )
            reports["docx"] = str(docx_file)

            logger.info(f"Successfully generated all reports for {company_name}")

        except Exception as e:
            logger.error(f"Error generating reports for {company_name}: {str(e)}")
            raise

        return reports

    def _clean_filename(self, company_name: str) -> str:
        """Clean company name for use in filenames."""
        # Replace problematic characters
        cleaned = company_name.replace(" ", "_")
        cleaned = cleaned.replace("/", "_")
        cleaned = cleaned.replace("\\", "_")
        cleaned = cleaned.replace(":", "_")
        cleaned = cleaned.replace("*", "_")
        cleaned = cleaned.replace("?", "_")
        cleaned = cleaned.replace('"', "_")
        cleaned = cleaned.replace("<", "_")
        cleaned = cleaned.replace(">", "_")
        cleaned = cleaned.replace("|", "_")

        # Remove multiple underscores
        import re

        cleaned = re.sub(r"_+", "_", cleaned)

        return cleaned.strip("_")


class MarkdownGenerator:
    """Generator for markdown reports."""

    def generate_report(self, content: str, file_path: str):
        """
        Generate a markdown report, overwriting any existing file.

        Args:
            content: Research content in markdown format
            file_path: Path to save the markdown file
        """
        try:
            file_path_obj = Path(file_path)

            # Check if file exists and log overwrite
            if file_path_obj.exists():
                logger.info(f"Overwriting existing markdown report: {file_path}")
            else:
                logger.info(f"Creating new markdown report: {file_path}")

            # Write file (overwrite mode)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)

            logger.info(f"Markdown report saved successfully: {file_path}")

        except Exception as e:
            logger.error(f"Error generating markdown report: {str(e)}")
            raise


class JSONGenerator:
    """Generator for JSON reports."""

    def generate_report(self, company_name: str, content: str, file_path: str):
        """
        Generate a JSON report, overwriting any existing file.

        Args:
            company_name: Name of the company
            content: Research content in markdown format
            file_path: Path to save the JSON file
        """
        try:
            file_path_obj = Path(file_path)

            # Check if file exists and log overwrite
            file_existed = file_path_obj.exists()
            if file_existed:
                logger.info(f"Overwriting existing JSON report: {file_path}")
            else:
                logger.info(f"Creating new JSON report: {file_path}")

            # Parse the markdown content to extract structured data
            parsed_data = self._parse_markdown_content(content)

            json_data = {
                "company_name": company_name,
                "generated_at": datetime.now().isoformat(),
                "research_content": content,
                "parsed_sections": parsed_data,
                "metadata": {
                    "format": "json",
                    "generator": "deep_research",
                    "version": "1.0",
                    "overwritten": file_existed,
                },
            }

            # Write file (overwrite mode)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(json_data, f, indent=2, ensure_ascii=False)

            logger.info(f"JSON report saved successfully: {file_path}")

        except Exception as e:
            logger.error(f"Error generating JSON report: {str(e)}")
            raise

    def _parse_markdown_content(self, content: str) -> Dict[str, Any]:
        """Parse markdown content to extract structured data."""
        sections = {}
        current_section = None
        current_content = []

        lines = content.split("\n")

        for line in lines:
            # Check for headers
            if line.startswith("# "):
                # Save previous section
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()

                # Start new section
                current_section = line[2:].strip()
                current_content = []

            elif line.startswith("## "):
                # Save previous section
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()

                # Start new subsection
                current_section = line[3:].strip()
                current_content = []

            else:
                current_content.append(line)

        # Save last section
        if current_section:
            sections[current_section] = "\n".join(current_content).strip()

        return sections


class DocxGenerator:
    """Generator for Word documents."""

    def generate_report(self, company_name: str, content: str, file_path: str):
        """
        Generate a Word document report, overwriting any existing file.

        Args:
            company_name: Name of the company
            content: Research content in markdown format
            file_path: Path to save the Word document
        """
        file_path_obj = Path(file_path)

        # Check if file exists and log overwrite
        if file_path_obj.exists():
            logger.info(f"Overwriting existing Word document: {file_path}")
        else:
            logger.info(f"Creating new Word document: {file_path}")

        if not Document:
            # Fallback to text file if python-docx not available
            logger.warning("python-docx not available, creating text file instead")
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(f"Word Document Report for {company_name}\n\n")
                    f.write(content)
                logger.info(f"Text file saved successfully: {file_path}")
            except Exception as e:
                logger.error(f"Error creating text file: {str(e)}")
                raise
            return

        try:
            doc = Document()

            # Add title
            title = doc.add_heading(f"{company_name} Research Report", 0)

            # Add metadata
            doc.add_paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            doc.add_paragraph(f"Generated by: AI Research Assistant")
            if file_path_obj.exists():
                doc.add_paragraph(f"Note: This report overwrites a previous version")
            doc.add_paragraph("")  # Empty line

            # Convert markdown to Word document
            self._convert_markdown_to_docx(content, doc)

            # Save document (overwrite mode)
            doc.save(file_path)

            logger.info(f"Word document saved successfully: {file_path}")

        except Exception as e:
            logger.error(f"Error generating Word document: {str(e)}")
            # Fallback to text file
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(f"Word Document Report for {company_name}\n\n")
                    f.write(content)
                    f.write(f"\n\nError generating Word document: {str(e)}")
                logger.info(f"Fallback text file saved: {file_path}")
            except Exception as fallback_error:
                logger.error(f"Failed to create fallback file: {str(fallback_error)}")
                raise

    def _convert_markdown_to_docx(self, content: str, doc):
        """Convert markdown content to Word document format."""
        lines = content.split("\n")

        for line in lines:
            if line.startswith("# "):
                # Main heading
                doc.add_heading(line[2:], 1)
            elif line.startswith("## "):
                # Subheading
                doc.add_heading(line[3:], 2)
            elif line.startswith("### "):
                # Sub-subheading
                doc.add_heading(line[4:], 3)
            elif line.startswith("- "):
                # Bullet point
                doc.add_paragraph(line[2:], style="List Bullet")
            elif line.startswith("**") and line.endswith("**"):
                # Bold text
                p = doc.add_paragraph()
                p.add_run(line[2:-2]).bold = True
            elif line.strip() == "":
                # Empty line - skip
                continue
            elif line.startswith("---"):
                # Horizontal rule - skip
                continue
            else:
                # Regular paragraph
                if line.strip():
                    doc.add_paragraph(line)
