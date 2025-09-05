// Dynamic Image Slideshow with data-bg attribute support
document.addEventListener('DOMContentLoaded', function() {
    const slides = document.querySelectorAll('.slide');
    let currentSlide = 0;
    
    // Set initial background images from data-bg attributes
    slides.forEach(slide => {
        const bgUrl = slide.getAttribute('data-bg');
        if (bgUrl) {
            slide.style.backgroundImage = `url('${bgUrl}')`;
            // Fallback to placeholder if image fails to load
            const img = new Image();
            img.onerror = function() {
                slide.style.backgroundImage = "linear-gradient(135deg, #667eea 0%, #764ba2 100%)";
            };
            img.src = bgUrl;
        } else {
            // Default gradient if no data-bg attribute
            slide.style.backgroundImage = "linear-gradient(135deg, #667eea 0%, #764ba2 100%)";
        }
    });
    
    function showNextSlide() {
        if (slides.length === 0) return;
        
        // Remove active class from current slide
        slides[currentSlide].classList.remove('active');
        
        // Move to next slide
        currentSlide = (currentSlide + 1) % slides.length;
        
        // Add active class to new slide
        slides[currentSlide].classList.add('active');
    }
    
    // Change slide every 4 seconds
    if (slides.length > 1) {
        setInterval(showNextSlide, 4000);
    }
});

// Ensure Bootstrap carousel is properly initialized
document.addEventListener('DOMContentLoaded', function() {
    // Initialize carousel manually if needed
    const carousel = document.getElementById('discoveryCarousel');
    if (carousel && typeof bootstrap !== 'undefined') {
        new bootstrap.Carousel(carousel, {
            interval: 6000,
            pause: 'hover',
            wrap: true,
            keyboard: true
        });
    }
    
    // Add click event listeners to arrows as backup
    const prevBtn = document.querySelector('.carousel-control-prev');
    const nextBtn = document.querySelector('.carousel-control-next');
    
    if (prevBtn && nextBtn) {
        prevBtn.addEventListener('click', function(e) {
            e.preventDefault();
            const carouselInstance = bootstrap.Carousel.getInstance(carousel);
            if (carouselInstance) {
                carouselInstance.prev();
            }
        });
        
        nextBtn.addEventListener('click', function(e) {
            e.preventDefault();
            const carouselInstance = bootstrap.Carousel.getInstance(carousel);
            if (carouselInstance) {
                carouselInstance.next();
            }
        });
    }
});

// Pause carousel on hover, resume on mouse leave
const carousel = document.getElementById('discoveryCarousel');
if (carousel) {
    carousel.addEventListener('mouseenter', function() {
        const carouselInstance = bootstrap.Carousel.getInstance(this);
        if (carouselInstance) {
            carouselInstance.pause();
        }
    });
    
    carousel.addEventListener('mouseleave', function() {
        const carouselInstance = bootstrap.Carousel.getInstance(this);
        if (carouselInstance) {
            carouselInstance.cycle();
        }
    });
}
// Force dropdown to initialize (for Bootstrap 5)
document.querySelectorAll('.dropdown-toggle').forEach(function(el) {
    new bootstrap.Dropdown(el);
});
