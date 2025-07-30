# 🔄 Pull Request

## 📋 Description

**Provide a clear and concise description of what this PR does.**

Fixes #(issue number) <!-- Link to the issue this PR addresses -->

## 🎯 Type of Change

Please mark the relevant option(s):

- [ ] 🐛 **Bug Fix**: Non-breaking change that fixes an issue
- [ ] ✨ **New Feature**: Non-breaking change that adds functionality
- [ ] 💥 **Breaking Change**: Fix or feature that would cause existing functionality to not work as expected
- [ ] 📖 **Documentation**: Changes to documentation only
- [ ] 🎨 **Code Quality**: Code refactoring, formatting, or optimization
- [ ] 🧪 **Tests**: Adding or updating tests
- [ ] 🔧 **Configuration**: Changes to build process, CI/CD, or configuration files

## 🔍 Changes Made

### Core Changes
**List the main changes made in this PR:**

- Change 1: [Brief description]
- Change 2: [Brief description]
- Change 3: [Brief description]

### Files Modified
**Key files changed (auto-generated list is fine, but highlight important ones):**

- `src/deep_research/agents/research_agent.py`: [What changed]
- `documentation/USAGE_GUIDE.md`: [What changed]
- Other files: [Brief summary]

## 🧪 Testing

### Testing Performed
**Describe the tests you ran to verify your changes:**

- [ ] **Unit tests**: All existing tests pass
- [ ] **Integration tests**: End-to-end workflow tested
- [ ] **Manual testing**: [Describe manual testing performed]
- [ ] **Performance testing**: [If applicable, describe performance impact]

### Test Results
```bash
# Include relevant test output
bandit -r src/ scripts/ *.py
# Result: PASSED

pylint src/deep_research/
# Result: 8.5/10

perflint src/deep_research/
# Result: 9.2/10
```

### New Tests Added
- [ ] Added unit tests for new functionality
- [ ] Added integration tests for workflow changes
- [ ] Updated existing tests to reflect changes
- [ ] No new tests needed (explain why)

## 📊 Performance Impact

**Describe the performance impact of your changes:**

- **Processing time**: [Faster/Slower/No change - with numbers if available]
- **Memory usage**: [Higher/Lower/No change]
- **API calls**: [More/Fewer/Same - with impact assessment]
- **Log file size**: [Increase/Decrease/No change]

## 🔒 Security Considerations

**Address security implications of your changes:**

- [ ] No security implications
- [ ] Security implications addressed (describe below)
- [ ] Security review needed

**Security notes:**
- [Any security considerations, API key handling, data privacy, etc.]

## 📖 Documentation

### Documentation Updated
- [ ] **README.md**: Updated to reflect changes
- [ ] **Usage Guide**: Updated with new features/changes
- [ ] **Configuration Guide**: Updated with new settings
- [ ] **Code Comments**: Added/updated inline documentation
- [ ] **Docstrings**: Added/updated function documentation
- [ ] No documentation changes needed

### Documentation Changes Made
**Describe documentation updates:**

- Updated `documentation/USAGE_GUIDE.md` with new logging features
- Added examples to README for new configuration options
- Updated inline comments for complex algorithms

## 🔧 Configuration Changes

### Environment Variables
**New or changed environment variables:**

```bash
# New variables (if any)
NEW_API_KEY=description_of_what_this_does

# Changed variables (if any)  
EXISTING_VAR=new_default_value  # Changed from old_value
```

### Dependencies
**New dependencies added:**

```bash
# New packages (if any)
pip install new-package>=1.0.0
```

**Dependencies removed:**
- `old-package`: No longer needed because...

## 💥 Breaking Changes

**Does this PR introduce breaking changes?**

- [ ] **No breaking changes**
- [ ] **Breaking changes** (describe below)

### Breaking Changes Description
**If there are breaking changes, describe:**

1. **What breaks**: [What existing functionality is affected]
2. **Migration path**: [How users can update their setup]
3. **Deprecation timeline**: [When old functionality will be removed]

### Migration Guide
```bash
# Example migration steps for users
# 1. Update environment variables
export NEW_VAR=value

# 2. Update command usage  
python run_research.py --new-flag

# 3. Update configuration files
# [Specific steps]
```

## 🔄 Backwards Compatibility

**How does this maintain backwards compatibility?**

- [ ] Fully backwards compatible
- [ ] Backwards compatible with deprecation warnings
- [ ] Breaking changes documented above

## 📝 Checklist

### Code Quality
- [ ] My code follows the project's coding standards
- [ ] I have performed a self-review of my code
- [ ] I have commented my code, particularly in hard-to-understand areas
- [ ] My changes generate no new warnings or errors

### Testing
- [ ] I have added tests that prove my fix is effective or that my feature works
- [ ] New and existing unit tests pass locally with my changes
- [ ] Any dependent changes have been merged and published

### Security & Quality Checks
- [ ] **Bandit security check**: Passes without new security issues
- [ ] **Pylint code quality**: Score 8.0+ or improved from previous score
- [ ] **Perflint performance**: Score 9.0+ or no performance regression
- [ ] No hardcoded secrets or API keys in code

### Documentation
- [ ] I have made corresponding changes to the documentation
- [ ] My changes are reflected in the README if they affect the public API
- [ ] I have updated the changelog (if applicable)

### Logging
- [ ] I have used the centralized logging system (no print statements)
- [ ] Log messages use appropriate levels (INFO/WARNING/ERROR)
- [ ] Sensitive information is not logged

## 🎯 Review Focus Areas

**What should reviewers pay special attention to?**

- **Algorithm changes**: [Point out specific logic changes]
- **Error handling**: [New error handling patterns]
- **Performance critical sections**: [Areas that could impact performance]
- **Security sensitive areas**: [Code that handles credentials, data, etc.]

## 📸 Screenshots

**If applicable, add screenshots to help explain your changes:**

[Insert screenshots here]

## 🔗 Related Issues/PRs

**Link related issues and PRs:**

- Closes #[issue number]
- Related to #[issue number]
- Depends on #[PR number]
- Blocked by #[issue number]

## 📞 Additional Notes

**Any additional information for reviewers:**

- Special deployment considerations
- Known limitations or future improvements needed
- Feedback on specific implementation decisions
- Questions for reviewers

---

## 📋 For Reviewers

### Review Checklist
- [ ] **Functionality**: Does the code do what it's supposed to do?
- [ ] **Code Quality**: Is the code well-written and maintainable?
- [ ] **Testing**: Are there adequate tests and do they pass?
- [ ] **Documentation**: Is the documentation clear and complete?
- [ ] **Security**: Are there any security concerns?
- [ ] **Performance**: Does this maintain or improve performance?
- [ ] **Backwards Compatibility**: Will this break existing functionality?

### Approval Criteria
- [ ] All automated checks pass (CI/CD, linting, security scans)
- [ ] Code review completed by at least one maintainer
- [ ] Documentation is adequate and accurate
- [ ] Tests cover new functionality and edge cases
- [ ] No security or performance regressions identified

**Thank you for contributing to Deep Research! 🚀** 