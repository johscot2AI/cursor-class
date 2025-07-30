"""
URL Finder utility for Deep Research.

This module provides functionality to find company URLs using Tavily search API.
"""

import asyncio
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from langchain_tavily import TavilySearch

logger = logging.getLogger(__name__)


@dataclass
class URLResult:
    """Result of a URL finding operation."""

    company_name: str
    url: str
    confidence_score: float

    # Additional metadata
    search_query: str = ""
    found_urls: List[str] = None
    verified: bool = False
    error: str = ""

    def __post_init__(self):
        if self.found_urls is None:
            self.found_urls = []


class URLFinder:
    """Simple URL finder using Tavily API."""

    def __init__(self, tavily_api_key: str = None):
        """Initialize the URL finder."""
        self.tavily_api_key = tavily_api_key or os.getenv("TAVILY_API_KEY")

        # Initialize Tavily search tool
        if self.tavily_api_key:
            self.tavily_search = TavilySearch(api_key=self.tavily_api_key, max_results=10)
        else:
            self.tavily_search = None
            logger.warning("Tavily API key not found")

    async def find_urls_batch(self, company_names: List[str]) -> List[URLResult]:
        """
        Find URLs for multiple companies.

        Args:
            company_names: List of company names to search for

        Returns:
            List of URLResult objects
        """
        if not self.tavily_search:
            logger.warning("Tavily search not available, returning mock results")
            return self._generate_mock_results(company_names)

        results = []

        for company_name in company_names:
            try:
                result = await self._find_single_company_url(company_name)
                results.append(result)
            except Exception as e:
                logger.error(f"Error finding URL for {company_name}: {str(e)}")
                results.append(
                    URLResult(
                        company_name=company_name,
                        url="",
                        confidence_score=0.0,
                        error=str(e),
                    )
                )

        return results

    async def _find_single_company_url(self, company_name: str) -> URLResult:
        """Find URL for a single company."""
        # Generate search queries
        search_queries = self._generate_search_queries(company_name)

        best_url = ""
        best_confidence = 0.0
        all_found_urls = []

        for query in search_queries:
            try:
                logger.info(f"Searching for: {query}")

                # Search using Tavily
                search_results = self.tavily_search.invoke({
                    "query": query
                })

                if search_results and "results" in search_results:
                    for result in search_results["results"]:
                        url = result.get("url", "")
                        title = result.get("title", "")

                        if url and self._is_valid_company_url(url, company_name):
                            all_found_urls.append(url)

                            # Calculate confidence score
                            confidence = self._calculate_confidence_score(
                                url, title, company_name
                            )

                            if confidence > best_confidence:
                                best_url = url
                                best_confidence = confidence

                # If we found a good URL, break
                if best_confidence > 0.8:
                    break

            except Exception as e:
                logger.error(
                    f"Error searching for {company_name} with query '{query}': {str(e)}"
                )
                continue

        return URLResult(
            company_name=company_name,
            url=best_url,
            confidence_score=best_confidence,
            search_query="; ".join(search_queries),
            found_urls=all_found_urls,
            verified=best_confidence > 0.7,
        )

    def _generate_search_queries(self, company_name: str) -> List[str]:
        """Generate search queries for finding company URLs."""
        queries = []

        # Basic searches
        queries.append(f"{company_name} official website")
        queries.append(f"{company_name} company homepage")
        queries.append(f"{company_name} corporate website")

        # Clean company name variations
        clean_name = self._clean_company_name(company_name)
        if clean_name != company_name:
            queries.append(f"{clean_name} official website")

        return queries

    def _clean_company_name(self, company_name: str) -> str:
        """Clean company name for better searching."""
        # Remove common suffixes
        suffixes = [
            r"\s+inc\.?$",
            r"\s+corp\.?$",
            r"\s+ltd\.?$",
            r"\s+llc\.?$",
            r"\s+co\.?$",
            r"\s+company$",
            r"\s+corporation$",
        ]

        cleaned = company_name
        for suffix in suffixes:
            cleaned = re.sub(suffix, "", cleaned, flags=re.IGNORECASE)

        return cleaned.strip()

    def _is_valid_company_url(self, url: str, company_name: str) -> bool:
        """Check if a URL is likely to be a valid company website."""
        if not url:
            return False

        # Basic URL validation
        if not url.startswith(("http://", "https://")):
            return False

        # Exclude common non-company domains
        excluded_domains = [
            "linkedin.com",
            "facebook.com",
            "twitter.com",
            "instagram.com",
            "youtube.com",
            "wikipedia.org",
            "crunchbase.com",
            "bloomberg.com",
            "reuters.com",
            "yahoo.com",
            "google.com",
            "amazon.com/dp",
            "glassdoor.com",
            "indeed.com",
            "zoominfo.com",
        ]

        for domain in excluded_domains:
            if domain in url.lower():
                return False

        return True

    def _calculate_confidence_score(
        self, url: str, title: str, company_name: str
    ) -> float:
        """Calculate confidence score for a URL match."""
        if not url:
            return 0.0

        score = 0.0
        company_lower = company_name.lower()
        url_lower = url.lower()
        title_lower = title.lower() if title else ""

        # URL domain contains company name
        if any(word in url_lower for word in company_lower.split() if len(word) > 3):
            score += 0.5

        # Title contains company name
        if any(word in title_lower for word in company_lower.split() if len(word) > 3):
            score += 0.3

        # URL looks like a main company website
        if (
            url_lower.endswith(".com")
            or url_lower.endswith(".net")
            or url_lower.endswith(".org")
        ):
            score += 0.1

        # URL is likely a homepage (no deep paths)
        if url.count("/") <= 3:
            score += 0.1

        return min(score, 1.0)

    def _generate_mock_results(self, company_names: List[str]) -> List[URLResult]:
        """Generate mock results when Tavily is not available."""
        results = []

        for company_name in company_names:
            # Generate a mock URL
            clean_name = self._clean_company_name(company_name)
            mock_url = f"https://www.{clean_name.lower().replace(' ', '').replace('-', '')}.com"

            results.append(
                URLResult(
                    company_name=company_name,
                    url=mock_url,
                    confidence_score=0.5,  # Mock confidence
                    search_query=f"Mock search for {company_name}",
                    found_urls=[mock_url],
                    verified=False,
                )
            )

        return results
