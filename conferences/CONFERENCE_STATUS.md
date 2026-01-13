# Conference Support Status

## Currently Supported Conferences

### ✅ Fully Working
- **AAMAS** (Autonomous Agents and Multiagent Systems)
  - [x] 2025 - Tested with 476 papers
  - [x] PDF download working
  - [x] Full pipeline tested
  
- **NeurIPS** (Neural Information Processing Systems) 
  - [x] 2023+ - Fixed with OpenReview API v2
  - [x] 2024 - Should work (uses same API)
  - [x] PDF download working
  - [x] Full pipeline tested (500 papers)

- **ICML** (International Conference on Machine Learning)
  - [x] Scraper implemented
  - [x] 2024 - Tested with 100 papers  
  - [x] Uses OpenReview API v2 for 2023+
  - [x] PDF download working
  - [x] Full pipeline tested

- **ICLR** (International Conference on Learning Representations)
  - [x] Scraper implemented  
  - [x] Uses OpenReview exclusively
  - [x] 2024 - Tested with 50 papers
  - [x] PDF download working
  - [x] Full pipeline tested

- **AAAI** (Association for the Advancement of Artificial Intelligence)
  - [x] Scraper implemented (hybrid DBLP + arXiv approach)
  - [x] Fast parsing with lxml (3 seconds vs 5+ minutes)
  - [x] Successfully scrapes 2866 papers from DBLP
  - [x] 57% arXiv coverage for abstracts and PDFs
  - [x] Full pipeline tested and working
  
- **IJCAI** (International Joint Conference on Artificial Intelligence)
  - [ ] Scraper not implemented
  - [ ] Different website structure
  
- **CVPR** (Computer Vision and Pattern Recognition)
  - [ ] Scraper not implemented
  - [ ] Uses CVF/IEEE system
  
- **ECCV** (European Conference on Computer Vision) 
  - [ ] Scraper not implemented
  - [ ] Uses CVF system
  
- **ICCV** (International Conference on Computer Vision)
  - [ ] Scraper not implemented
  - [ ] Uses CVF/IEEE system

## Implementation Priority
1. **ICLR** - Uses OpenReview, should be easy to adapt from NeurIPS
2. **ICML** - Also uses OpenReview for recent years
3. **AAAI** - Popular AI conference
4. **IJCAI** - Major AI conference
5. **CVPR/ECCV/ICCV** - Computer vision conferences (lower priority for MARL research)

## Notes
- OpenReview conferences (NeurIPS, ICML, ICLR) share similar API structure
- AAMAS has its own proceedings website
- Vision conferences use CVF/IEEE systems with different structures
- Some conferences may require different PDF download strategies

## Testing Status
| Conference | Scraping | PDF Download | Full Pipeline | Notes |
|------------|----------|--------------|---------------|-------|
| AAMAS 2025 | ✅ | ✅ | ✅ | 476 papers analyzed successfully |
| NeurIPS 2023 | ✅ | ✅ | ✅ | 500 papers tested successfully |
| NeurIPS 2024 | ✅ | ⏳ | ⏳ | Ready to test |
| ICLR 2024 | ✅ | ✅ | ✅ | 50 papers tested successfully |
| ICML 2024 | ✅ | ✅ | ✅ | 100 papers tested successfully |
| AAAI 2024 | ✅ | ✅* | ✅ | Fast scraper, 57% arXiv coverage for PDFs |

Last Updated: 2025-09-05