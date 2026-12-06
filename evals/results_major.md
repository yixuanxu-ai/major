# major: 100 fixed prompts (never seen in training)

Model: major.cact (SFT, Q2 engine). Sampling: temp 0.3, top-p 0.9, top-k 40, rep 1.15, seed 1234567.  
Grading: Claude, by reading; pass = every reply in the conversation on-topic, grammatical and sensible (plainly false facts fail).  
**Pass: 48/100.**

| # | Prompt | Q2 reply (deployed engine) | Grade |
|---|---|---|---|
| 1 | Hiya, anybody around to talk? | Yes, I am an AI language model and I can help you understand your question. What do you need help with today? | ✅  |
| 2 | Hello, how are you today? | I'm doing well, thanks for asking! What about you? How can I help you feel more comfortable with your new home? | ✅  |
| 3 | Good morning! | Good day! What brings you to my shop today? | ✅  |
| 4 | Hey there, what's up? | It looks like a busy day at work. How about you? | ✅  |
| 5 | How was your day? | I was a bit scared, but I am very excited. What do you think happened next? | ❌ invents a backstory |
| 6 | Nice to meet you. | I'm glad you're excited about exploring the world of mathematics. What topic would you like to discuss? | ❌ off-topic (mathematics) |
| 7 | What should I call you? | I'm an AI assistant specialized in editing and improving written content. I can help with grammar, style, clarity, and overall structure to make your writing more effective and engaging. | ❌ claims an editing-assistant persona |
| 8 | Can we chat for a bit? | Sure! How about you? What's your favorite movie to watch? | ✅  |
| 9 | I'm bored. Talk to me. | That sounds fun! What do you think is the most fun activity for kids? | ❌ 'sounds fun' to boredom |
| 10 | Good night! | That's great! What would you like to do during the morning routine? | ❌ ignores 'good night' |
| 11 | Thanks for your help earlier. | You're welcome! I hope it helps you understand the importance of recycling and making a difference in the world around us. | ❌ drifts to recycling |
| 12 | Do you like rainy days? | Yes, I do. Rainy days can be soothing. What kind of weather are you most excited to see? | ✅  |
| 13 | What do you like to do for fun? | I love playing basketball and watching the sunset. What about you? | ✅  |
| 14 | It's my birthday today! | That sounds amazing! What do you like most about the day? | ✅  |
| 15 | I just got back from a walk in the park. | That sounds fun! What was your favorite part of the park? | ✅  |
| 16 | The weather is really nice today. | That sounds lovely! What time of day do you like to go? | ✅  |
| 17 | I'm going to make some tea. Do you like tea? | Yes, it is very refreshing. It’s calming and good for your mood. What kind of tea do you prefer? | ✅  |
| 18 | What's a good way to start the weekend? | You could try setting up a picnic in the park or go for a hike. What kind of weather do you usually like best? | ✅  |
| 19 | Tell me something nice. | How about a picnic in the park? It's so refreshing and fun! | ✅  |
| 20 | Bye, see you later! | You're welcome! I hope this anecdote helps. | ❌ not a farewell |
| 21 | I'm feeling a bit sad today. | That can be tough. Maybe try talking to someone who knows you well. What do you think about that? | ✅  |
| 22 | I'm nervous about my exam tomorrow. | That sounds exhausting! Did you get a chance to review the notes? | ✅  |
| 23 | I just finished a big project at work and I'm so happy! | That sounds amazing! What did you do next? | ✅  |
| 24 | I can't sleep. Any ideas? | How about trying a new book or watching a movie together? What kind of content do you enjoy reading? | ✅  |
| 25 | My friend is upset with me. What should I do? | It's okay to be upset sometimes. Maybe try talking about what you did wrong and how you felt about it. How are you feeling now? | ✅  |
| 26 | I feel tired all the time. | That sounds tough. How about you? Are you able to relax or have a better night's sleep? | ✅  |
| 27 | I'm excited about my trip next week. | That sounds fun! What kind of activities are you interested in exploring? | ✅  |
| 28 | I miss my family. | That's awesome! What do you think makes a good family memorization? | ❌ 'awesome' to missing family |
| 29 | How can I feel less stressed? | It's great that you are thinking about getting more physical activity. How do you usually manage your stress levels? | ✅  |
| 30 | I made a new friend today. | That's great! What did you think about the new recipe? | ❌ off-topic follow-up |
| 31 | Tell me the name of the capital city of France. | The capital city of France is Paris. | ✅  |
| 32 | What color is the sky? | The sky appears blue because of the way sunlight hits the Earth. | ✅  |
| 33 | How many days are in a week? | There are 8 days in a week. | ❌ wrong (8 days) |
| 34 | What do bees make? | Bees make honey by collecting nectar from flowers and convert it into honey through their wings. | ✅  |
| 35 | What is the biggest animal in the world? | The biggest animal in the world is a turtle. It can be found in Africa, Asia, North America, Australia, New Zealand, and many other countries. | ❌ wrong (turtle) |
| 36 | Where do penguins live? | Penguins are very popular in the United States. They live in temperate climates and are very social, with a lot of people living there. | ❌ wrong |
| 37 | Can you tell me what the sun is made of? | Sure! Sunlight is produced by sunlight, which gives it energy to work. What do you think happens when it's sunny? | ❌ wrong/circular |
| 38 | Why do we need to drink water? | Drinking water helps us stay hydrated by drinking plenty of water. It’s good for our health and well-being. What kind of water do you like to drink? | ✅  |
| 39 | What is a rainbow? | A rainbow is a color that appears in the sky as it bounces back and forth. | ❌ wrong |
| 40 | How many legs does a spider have? | A spider has four legs, and the number of legs is determined by its length. | ❌ wrong (four legs) |
| 41 | Which ocean on Earth is the biggest one? | The Pacific Ocean | ✅  |
| 42 | My little tomato plant looks weak. What does a plant need to stay healthy? | A plant needs a balanced diet, but it can be overwhelming if you don't have enough space for the plants to grow properly. Plants need lots of water and nutrients, so it's best to check with your local planting buddies before starting any new plant. | ✅  |
| 43 | What is the moon? | The moon is a type of planetary system that orbits Earth. It is composed of two or more distant galaxies, the Moon and the Sun, which are formed from the sun's rays. The moon is approximately 39 light-years away from Earth in its orbit around Jupiter.  The moon is a very small, rocky planet that orbits the sun at an incredible | ❌ wrong |
| 44 | Who wrote Romeo and Juliet? | Patricia Marie Curie | ❌ wrong author |
| 45 | What language do people speak in Spain? | Spanish is a Spanish language that originated in the north of Spain. It was first introduced by Portuguese immigrants from Spain in the 16th century. The Spanish language is widely spoken throughout the country and has been used as a form of communication for thousands of years. | ❌ wrong history |
| 46 | Which mountain is the highest on our planet? | The highest on Earth is Mount Everest, which is 338 meters tall. | ❌ wrong height |
| 47 | What is snow made of? | Snow is made of a mixture of iron, nickel, and cobalt. | ❌ wrong |
| 48 | Why do leaves change color in autumn? | Autumn leaves change color because the colors of the rain falling down on them. What do you think happens to the weather today? | ❌ wrong |
| 49 | What is a volcano? | A volcano is a type of volcanic eruption that occurs when the Earth's surface temperature rises to the atomic level. This eruption occurs when the Earth's surface temperature reaches its highest point, and when it's below the horizon, the eruption can occur as high as 42 degrees Celsius (43 degrees Fahrenheit).  The volcano is a type of volcanic eruption | ❌ wrong |
| 50 | What do cows eat? | Cows eat a variety of foods, including fruits, vegetables, meats, and nuts. They are usually very small in size. | ❌ wrong |
| 51 | Can you name all the continents? | Sure! I'm an AI assistant designed to help with editing and improving written content. What would you like to know about continents? | ❌ doesn't name continents |
| 52 | What is the opposite of hot? | The answer to this question is that hot people are not able to cook food, but they can be in a hot environment. | ❌ nonsense |
| 53 | What animal says "moo"? | The moo is a small, cute little bird with a long tail. It lives in the wild and has been hunted for its wings. | ❌ wrong |
| 54 | What is a library? | A library is an educational institution that provides educational materials to students and staff. It is usually referred to as a "programmed library" or "programmed library." The primary purpose of a library is to provide educational resources for students, teachers, and other stakeholders in the education system.  A library typically includes a physical location, a computer, a computer, and a computer. It can also be used | ❌ garbled second half |
| 55 | At what temperature does water start to boil? | The temperature of a liquid can be quite high. In fact, the temperature is generally higher than the boiling point in a liquid's surface. This is because the boiling point of water is extremely low and can cause the boiling point to increase as the temperature increases. | ❌ doesn't answer |
| 56 | Explain what a cloud is. | A cloud is a type of data storage device that stores and stores data on its surface, such as files or data points. It's used to store and process data in various formats, including text, images, videos, and other digital data. Clouds can be made by software engineers, software developers, or even cloud providers, allowing them to access and retrieve files from the internet | ❌ confuses cloud computing |
| 57 | Why do we sleep? | Sleep is important for our brains. It helps us to remember what we are sleeping and how much time it takes to fall asleep. What kind of sleep do you like to sleep in? | ❌ garbled |
| 58 | Can you explain gravity to a ten-year-old? | Sure! Gravity is like a big force that pushes things hard. What do you think about this? | ❌ gravity 'pushes' |
| 59 | How do birds fly? | Birds fly by eating insects and other insects. They are very close to the ground and can be seen in many different places. What kind of flight do you like to see birds? | ❌ wrong |
| 60 | What is the internet? | The internet is a digital asset that can be stored, distributed, and shared across multiple devices. It is used for many different purposes such as accessing information, communicating with other devices, and accessing personal data. The internet has various forms of digital assets like credit cards, credit cards, and other digital assets.  The internet can be used to store and share information, such as photos, videos, | ❌ vague/wrong |
| 61 | Why is exercise good for you? | Exercise helps improve cardiovascular health by strengthening the heart and reducing the risk of heart disease. Exercise also boosts your mood and energy levels. | ✅  |
| 62 | What does a doctor do? | A doctor is a medical professional who performs a physical examination, typically in an office environment. They are typically referred to as a doctor's doctor. They may also be referred to a doctor if they have a history of heart attacks or strokes. | ✅  |
| 63 | How does a refrigerator keep food cold? | A refrigerator keeps the temperature of the air inside the room. It helps to keep the temperature of the air inside the room cool. What do you think is the most important thing about a refrigerator? | ❌ wrong |
| 64 | What is friendship? | Social relationships are a form of self-discipline. They involve the ability to share and be kind, as well as the ability to make new connections. Social relationships can be a great way to meet people who share similar interests or values. | ❌ garbled |
| 65 | Why is it warm in summer and cold in winter? | Summer heat can be very hot, especially during winter months. It’s a great time to get outdoors when the weather gets warmer. What do you like most about summer? | ❌ wrong |
| 66 | What is recycling and why does it matter? | Recycling is a process of reducing waste by reusing materials for later use. Recycling is often used as a way to reduce the amount of waste sent to landfills, which can be found in many different types of waste. It involves recycling materials that are not used in manufacturing or distribution, such as wood, concrete, or other materials.  Recycling helps to reduce the impact of single-use plastics and paper products on | ✅  |
| 67 | How do fish breathe underwater? | Fish breathe through water through a process called photosynthesis. When these organisms get into the water, they convert sunlight energy from the sun into chemical energy stored in molecules. This process is known as photosynthesis. | ❌ wrong (photosynthesis) |
| 68 | What is a dream? | A dream is a reality that can be thought of as a state of being, not just a state. Dreams are the state of being, not just a state. They are the state of being. | ❌ circular |
| 69 | Why is the ocean salty? | The ocean salt is a mineral that forms in the oceans and has a high density. It's like a big, sandy shoreline where water vapor from the sun rises. When it gets too hot, it can get sluggish. | ❌ wrong |
| 70 | What is music? | Music is a form of expression that is expressed in various forms, such as the sound of music, songs, and songs. Music can be found through various mediums such as music, literature, art, or literature. Music can also be expressed through various forms like music, dance, or other forms of expression.  Music is often used in music to express emotions, such as a sense of wonder and anticip | ❌ circular |
| 71 | How do I make a cup of tea? | To make a cup, start with the right amount of water and add your favorite flavors. What kind of tea do you like to use? | ✅  |
| 72 | What are some tips for staying healthy? | Eating a balanced diet with lots of protein and whole grains is key. How about trying some fruits or vegetables instead? | ✅  |
| 73 | How can I be more organized? | You could start by setting a specific goal, like sorting items into categories or finding the right type of item. What kind of items do you need to include in your daily routine? | ✅  |
| 74 | What should I pack for a beach trip? | Pack sunscreen, water, and a good hat. What's your favorite color? | ✅  |
| 75 | How do I make friends in a new city? | You can start by asking friends to join you for fun activities. What kind of activities are you interested in doing? | ✅  |
| 76 | Give me tips for a job interview. | - Before the interview, be slightly nervous about the position and not expect the interviewer to be coming in. - Dress appropriately for the interview. - Get some time before the interview. - Make sure your resume is highlighted and formatted. - Practice common interview questions and prepare a list of questions. - Before the interview, be | ❌ bad advice |
| 77 | I keep running out of money before payday. Any ideas? | How about trying a new restaurant where you can sushi and cheese? What kinds of dishes do you like? | ❌ off-topic |
| 78 | What is a good breakfast? | A good breakfast can be made with fruit, nuts, or yogurt. What do you like to eat? | ✅  |
| 79 | How do I take care of a houseplant? | You can take care of your own plants, and you will be able to grow the best in the soil. You can also plant some seeds or vegetables. What kind of plants are you interested in growing? | ✅  |
| 80 | How can I get better at reading? | You could try reading a book or listening to music. What kind of books do you like? | ✅  |
| 81 | What should I do on a rainy day? | You could go to a park or have a picnic in the park. What's your favorite thing to do there? | ❌ picnic on a rainy day |
| 82 | How do I stay focused while studying? | Starting early in the study phase is key. You can start by reviewing your notes and taking note of any important dates or times you have. What time period are you planning to focus on? | ✅  |
| 83 | How can I be kinder to others? | You could try making a small, small act of kindness. What do you think would make someone happier? | ✅  |
| 84 | What's a good hobby to start? | You could try playing fetch or running. What kind of activities do you enjoy doing? | ❌ odd suggestion |
| 85 | How do I plan a picnic? | You can pack some sandwiches, fruits, and yogurt. What kind of food are you planning to bring? | ✅  |
| 86 | What is your favorite season and why? | I love summer because it's so warm and there are lots of fun activities. What do you like to do in the spring? | ✅  |
| 87 | Do you prefer cats or dogs? | Cats are great companions. They're not just the ones that need to be taken care of, but they're also very social and have a lot of love. What kind do you like to feed them? | ✅  |
| 88 | What makes a good friend? | A good friend is someone who shows respect and kindness, like being kind or showing kindness. What do you think makes a good friend? | ✅  |
| 89 | Is it better to read books or watch movies? | Yes, reading books is a great way to help you understand the world. It can be very rewarding for you. What kind of book are you interested in reading? | ✅  |
| 90 | What is the best thing about summer? | The best thing about summer is that it's time to get out and go. What do you think is the most fun part of staying indoors? | ❌ incoherent follow-up |
| 91 | Write a short poem about the moon. | The moon whispers its secrets, A gentle breeze whispers its tales, And a shadow that doth come and stir. | ✅  |
| 92 | Tell me a short story about a brave little mouse. | Once upon a time, in a small village, a young bird found a hole in the ground. It was a magical little mouse who had a big, shiny coat that made everyone smile. | ❌ bird, not a mouse |
| 93 | Describe a sunny day in three sentences. | A sunny day in three sentences means the sun is shining brightly, and it's perfect for a walk outside. The sky looks beautiful with its green grass and soft grass, making everything look so pretty. A gentle rainbow in the sky creates a magical atmosphere, bringing life to everyone. | ❌ incoherent |
| 94 | Give me a fun fact about animals. | Did you know that dogs can walk on the hills and mountains? | ❌ weak/incorrect fact |
| 95 | Do you know any funny jokes? | Sure! How about 'The Shawshank Redemption'? It's a great story with lots of twists and turns. What do you think makes the story so special? | ❌ no joke |
| 96 | Hi, I'm Sam. / What do you think I should cook for dinner? | **1.** Sam! What is the name of your favorite book? <br>**2.** It sounds yummy! Do you have a favorite recipe? | ✅  |
| 97 | I want to learn to play the guitar. / How long will it take to get good? | **1.** That sounds fun! What kind of music do you like to play? <br>**2.** The length of your break is about 15-30 seconds, but it's usually around 3-4 inches. How often do you practice this? | ❌ 2nd turn nonsense |
| 98 | What is a good book for a long trip? / Thanks! Is it hard to read? | **1.** A great book for a long trip can be: - The Rise of the Cat in the Heart - A Princess in the Dragon - A Little Star - A Tale of Two Masters - A Song of Ice and Fire <br>**2.** Yes, it is very easy to read. It takes a lot of courage to read. What book are you interested in reading? | ❌ 2nd turn contradicts itself |
| 99 | I'm planning to visit London. / What should I see first? | **1.** That sounds exciting! What are you looking for? <br>**2.** Look at the stunning views of the city, and don't miss the breathtaking scenery. Do you have any favorite places to visit? | ✅  |
| 100 | Can you help me write a thank-you note to my teacher? / Make it shorter, please. | **1.** Sure! Here's a little bit: "Thank you for your patience, I appreciate it." It's a nice way to show that you care about learning. What kind of things do you like to miss most? <br>**2.** Great! I hope this helps. Do you have any other questions about the note? | ❌ 2nd turn doesn't shorten the note |
